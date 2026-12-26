"""Anbindung des Sprachmodells über die OpenAI-kompatible Schnittstelle.

Ollama und viele andere Anbieter sprechen dieselbe Schnittstelle. Ein Modellwechsel ist
deshalb nur Konfiguration:

    LLM_BASE_URL          Adresse, Standard http://127.0.0.1:11434/v1 (Ollama)
    LLM_MODEL             Modellname, Standard bei OpenAI gpt-6-luna, sonst qwen3.5:9b
    LLM_API_KEY           Schlüssel; Ollama braucht keinen. Nie ins Repository schreiben.
    LLM_TEMPERATURE       Standard 0; leer = Voreinstellung des Anbieters
    LLM_SEED              Standard 7; leer = nicht senden. Entfällt bei gpt-6-luna.
    LLM_REASONING_EFFORT  Standard none (Denkmodus aus); leer = nicht senden, bei gpt-6-luna immer none
    LLM_TIMEOUT           Sekunden je Anfrage, Standard 180. Für den Verbindungsaufbau gelten höchstens 10 s.
    LLM_MAX_TOKENS        Höchstzahl Token je Antwort, Standard 2048; leer = keine Grenze. Wiederholt sich
                          das Modell endlos, bricht die Anfrage damit nach Minuten ab statt am Zeitlimit.
"""

import asyncio
import json
import os
import time
import urllib.request
from dataclasses import asdict, dataclass, replace

import httpx2
import openai

import systeminfo

DEFAULT_BASE_URL = "http://127.0.0.1:11434/v1"
DEFAULT_MODEL = "qwen3.5:9b"
OPENAI_BASE_URL = "https://api.openai.com/v1"
LUNA_MODEL = "gpt-6-luna"
# Der Anbieter hat die Anfrage nicht bearbeitet: Schlüssel, Modellname, Kontingent oder Überlastung.
OUTAGE_STATUS = {401, 403, 404, 429, 502, 503, 504}
CONNECT_TIMEOUT = 10.0
# Arten technischer Fehler, im Protokoll unter error.kind
TIMEOUT, TRUNCATED, INVALID_JSON, OUTAGE, ABORTED, OTHER = (
    "zeitlimit", "abgeschnitten", "ungueltiges_json", "ausfall", "abgebrochen", "sonstiges")


class LlmError(Exception):
    """Technischer Fehler beim Sprachmodell, mit einer für Menschen lesbaren Meldung.

    Bei OUTAGE war das Modell gar nicht nutzbar. So ein Lauf sagt nichts über das Modell aus und wird in Messreihen
    wiederholt. Zeitlimit, abgeschnittene Antwort und ungültiges JSON sind dagegen Ergebnisse des Laufs.
    """

    def __init__(self, message: str, kind: str = OTHER):
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class LlmSettings:
    base_url: str
    model: str
    temperature: float | None
    seed: int | None
    reasoning_effort: str | None
    timeout: float
    max_tokens: int | None = None

    @classmethod
    def from_env(cls, model: str | None = None) -> "LlmSettings":
        def read(name: str, default: str, cast):
            value = os.environ.get(name, default).strip()
            try:
                return cast(value) if value else None
            except ValueError:
                raise LlmError(f"{name}={value!r} ist keine gültige Zahl.")

        base_url = os.environ.get("LLM_BASE_URL") or DEFAULT_BASE_URL
        default_model = LUNA_MODEL if base_url.rstrip("/") == OPENAI_BASE_URL else DEFAULT_MODEL
        return cls(
            base_url=base_url,
            model=model or os.environ.get("LLM_MODEL") or default_model,
            temperature=read("LLM_TEMPERATURE", "0", float),
            seed=read("LLM_SEED", "7", int),
            reasoning_effort=read("LLM_REASONING_EFFORT", "none", str),
            timeout=read("LLM_TIMEOUT", "180", float) or 180.0,
            max_tokens=read("LLM_MAX_TOKENS", "2048", int),
        )

    def to_dict(self) -> dict:
        return asdict(self)  # enthält bewusst keinen Schlüssel


def ollama(settings: LlmSettings, path: str, body: dict | None = None, timeout: float = 5) -> dict:
    """Anfrage an die eigene Schnittstelle von Ollama, nur für Angaben über das Modell. Der Agent nutzt sie nicht."""
    request = urllib.request.Request(settings.base_url.rstrip("/").removesuffix("/v1") + path,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def model_server(settings: LlmSettings) -> dict:
    """Stand des geladenen Modells und seine Verteilung auf CPU und GPU. Leer, wenn der Server das nicht nennt.

    Nur Ollama kann das. Bei anderen Anbietern steht das antwortende Modell bei jeder Anfrage in Llm.calls.
    """
    if ":11434" not in settings.base_url:
        return {}
    try:
        loaded = next((item for item in ollama(settings, "/api/ps")["models"] if item["name"] == settings.model), {})
        return {"ollama": ollama(settings, "/api/version")["version"],
                "model_digest": loaded.get("digest", "")[:12] or None, "context_length": loaded.get("context_length"),
                "quantization": (loaded.get("details") or {}).get("quantization_level"),
                "memory": systeminfo.memory_split(loaded.get("size"), loaded.get("size_vram"))}
    except (OSError, ValueError, KeyError):
        return {}


class Llm:
    """Schickt Nachrichten an das Modell und merkt sich Dauer und Tokenzahl jeder Anfrage."""

    def __init__(self, settings: LlmSettings):
        if settings.model == LUNA_MODEL:
            # Chat Completions unterstützt Funktionsaufrufe mit Luna nur ohne Denkmodus.
            settings = replace(settings, reasoning_effort="none", seed=None)
        self.settings = settings
        self.calls: list[dict] = []
        self._client = openai.AsyncOpenAI(
            base_url=settings.base_url, api_key=os.environ.get("LLM_API_KEY") or "nicht-noetig",
            timeout=openai.Timeout(settings.timeout, connect=min(CONNECT_TIMEOUT, settings.timeout)), max_retries=0)

    async def aclose(self) -> None:
        await self._client.close()

    async def chat(self, phase: str, messages: list[dict], tools: list[dict] | None = None,
                   schema: dict | None = None):
        options: dict = {}
        for name in ("temperature", "seed", "reasoning_effort"):
            if getattr(self.settings, name) is not None:
                options[name] = getattr(self.settings, name)
        if self.settings.max_tokens is not None:
            limit_parameter = "max_completion_tokens" if self.settings.model == LUNA_MODEL else "max_tokens"
            options[limit_parameter] = self.settings.max_tokens
        if tools:
            options["tools"] = tools
        if schema:
            options["response_format"] = {
                "type": "json_schema", "json_schema": {"name": phase, "strict": True, "schema": schema}}

        start = time.perf_counter()

        def record(finish_reason: str, usage=None, model: str | None = None, text: str | None = None) -> None:
            """Auch gescheiterte Anfragen stehen im Protokoll, sonst fehlt dort die meiste Zeit."""
            self.calls.append({
                "phase": phase, "seconds": round(time.perf_counter() - start, 2),
                "prompt_tokens": usage.prompt_tokens if usage else None,
                "completion_tokens": usage.completion_tokens if usage else None,
                "finish_reason": finish_reason, "model": model,
                "text": text})  # Wortlaut der Antwort. Fehlertexte des Anbieters gehören nicht hierher, siehe unten.

        try:
            response = await self._client.chat.completions.create(
                model=self.settings.model, messages=messages, **options)
        except asyncio.CancelledError:
            record(ABORTED)
            raise
        except openai.APIConnectionError as error:
            # Ein Zeitlimit beim Verbinden heißt: Der Server ist weg. Nur beim Warten auf die Antwort rechnet das Modell.
            if isinstance(error, openai.APITimeoutError) and not isinstance(error.__cause__, httpx2.ConnectTimeout):
                record(TIMEOUT)
                raise LlmError(f"Das Modell {self.settings.model} hat nach {self.settings.timeout:g} s nicht "
                               "geantwortet.", TIMEOUT)
            record(OUTAGE)
            raise LlmError(f"Das Sprachmodell ist unter {self.settings.base_url} nicht erreichbar. Läuft Ollama?", OUTAGE)
        except openai.APIStatusError as error:
            # Bei diesen drei nennt der Anbieter Teile des Schlüssels oder die Organisation. Das gehört in kein Protokoll.
            reason = {401: "Der Schlüssel in LLM_API_KEY fehlt oder ist ungültig.",
                      403: "Der Schlüssel in LLM_API_KEY darf dieses Modell nicht nutzen.",
                      429: "Anfragegrenze oder Guthaben erschöpft."}.get(error.status_code, error.message)
            kind = OUTAGE if error.status_code in OUTAGE_STATUS else OTHER
            record(kind)
            raise LlmError(f"Das Sprachmodell meldet Fehler {error.status_code}: {reason}", kind)
        if not response.choices:
            record(OTHER)
            raise LlmError("Das Sprachmodell hat keine Antwort geliefert.")
        choice = response.choices[0]
        # Ohne den Wortlaut ließe sich bei ungültigem JSON oder abgeschnittener Antwort nicht mehr klären, was los war.
        record(choice.finish_reason, response.usage, getattr(response, "model", None),
               choice.message.content or getattr(choice.message, "refusal", None) or "")
        if choice.finish_reason == "length":
            # Eine abgeschnittene Antwort ist unbrauchbar: halbe Tool-Aufrufe oder halbes JSON.
            limit = f"die Obergrenze von {self.settings.max_tokens} Token" if self.settings.max_tokens else "die Längengrenze"
            raise LlmError(f"Die Antwort des Modells {self.settings.model} hat {limit} erreicht und wurde abgeschnitten. "
                           "Meist wiederholt sich das Modell dann endlos.", TRUNCATED)
        return choice.message

    async def chat_json(self, phase: str, messages: list[dict], schema: dict) -> dict:
        """Strukturierte Ausgabe. Bei ungültigem JSON gibt es genau einen zweiten Versuch."""
        for _ in range(2):
            message = await self.chat(phase, messages, schema=schema)
            try:
                data = json.loads(message.content or "")
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict) and all(key in data for key in schema.get("required", [])):
                return data
        raise LlmError(f"Das Modell hat in der Phase „{phase}“ zweimal kein gültiges JSON geliefert.", INVALID_JSON)
