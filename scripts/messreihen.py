"""Messreihen V1 bis V6 und den Hardwarevergleich starten, fortsetzen und auswerten.

Aufruf aus dem Projektverzeichnis, Ollama läuft (siehe docs/versuchsplan.md):

    .venv/bin/python scripts/messreihen.py status                 # was ist fertig, was fehlt, wie lange noch?
    .venv/bin/python scripts/messreihen.py start v1-qwen          # eine Reihe starten oder fortsetzen
    .venv/bin/python scripts/messreihen.py start lokal            # alle kostenlosen Pflichtreihen nacheinander
    .venv/bin/python scripts/messreihen.py start v1-qwen --dry-run    # nur den Befehl zeigen
    .venv/bin/python scripts/messreihen.py start v1-luna --paid --limit 1   # kostenpflichtig, erst ein Lauf
    .venv/bin/python scripts/messreihen.py auswertung v1

    .venv/bin/python scripts/messreihen.py hardware               # Rechner und geladenes Modell anzeigen
    .venv/bin/python scripts/messreihen.py hardware --load        # dazu das Modell laden und mit „ollama ps“ vergleichen
    .venv/bin/python scripts/messreihen.py start hw-kalibrierung  # Hardwarevergleich, siehe docs/hardware.md
    .venv/bin/python scripts/messreihen.py start hw

SERIES legt jede Reihe vollständig fest, auch die Umgebungsvariablen. Einstellungen aus der Shell gelten nicht.
Abbrechen geht jederzeit mit Ctrl+C. Fertige Läufe bleiben, der angefangene wird beim nächsten Start wiederholt.

Eine Reihe startet nur mit committetem Code und nur, wenn die vorhandenen Läufe aller Reihen damit vergleichbar sind:
gleicher Code, gleiche Messsteuerung (dieses Skript), gleiche Versionen, gleiche Modelleinstellungen, gleicher Rechner.
Der Hardwarevergleich ist davon getrennt: Er vergleicht Rechner miteinander und geht nie in V1 bis V6 ein.
Ist das Modell oder der Shop nicht erreichbar, hält die Reihe an. Solche Ausfälle bleiben als Protokoll liegen, zählen
aber nicht.
"""

import argparse
import asyncio
import ctypes
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from contextlib import aclosing, contextmanager
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import agent  # noqa: E402
import auswertung  # noqa: E402
import demo_check  # noqa: E402
import systeminfo  # noqa: E402
from agent_llm import (ABORTED, DEFAULT_BASE_URL, LUNA_MODEL, OPENAI_BASE_URL, TIMEOUT, Llm, LlmError, LlmSettings,  # noqa: E402
                       ollama)

RESULTS_DIR = ROOT / "ergebnisse"
REPEAT = 3
WEBSITE_PORT = 5055  # eigener Port, damit nicht aus Versehen eine andere laufende Website gemessen wird
QWEN, LLAMA = "qwen3.5:9b", "llama3.1:8b"
FULL, SUBSET, WORDINGS = "testsatz.json", "testsatz_teilmenge.json", "testsatz_formulierung.json"
OLLAMA_STATE = ("ollama", "model_digest", "context_length")  # aus agent_llm.model_server()

# Skripte, die bestimmen, wie gemessen wird. Ihr Stand steht in jedem Protokoll und muss in allen Reihen gleich sein.
# scripts/auswertung.py gehört nicht dazu: Es ändert keine Läufe und lässt sich jederzeit neu ausführen.
CONTROL_PATHS = ("scripts/messreihen.py", "scripts/demo_check.py")

# Hardwarevergleich, siehe docs/hardware.md. Die Rundenzahl steht nach der Kalibrierung fest und gilt für alle Rechner.
# Sie liegt bei den Ergebnissen und nicht hier, damit ihr Eintrag weder Code noch Messsteuerung ändert.
ROUNDS_FILE = "ergebnisse/hardware/runden.json"
MAX_ROUNDS, TARGET_HOURS = 5, 4.5
UNLOAD_SECONDS, LOAD_SECONDS, PROBE_SECONDS = 120, 600, 600
PROBE_TEXT = "\n".join(f"Regal {number}: {number * 7 % 50} Ladegeräte, {number * 3 % 40} Kabel." for number in range(1, 61))


def fixed_rounds() -> int | None:
    """Rundenzahl aus ROUNDS_FILE. None, solange dort keine ganze Zahl von 1 bis MAX_ROUNDS steht."""
    try:  # utf-8-sig, weil Windows-Editoren oft ein BOM voranstellen
        rounds = json.loads((ROOT / ROUNDS_FILE).read_text(encoding="utf-8-sig"))["runden"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return rounds if type(rounds) is int and 1 <= rounds <= MAX_ROUNDS else None


@dataclass(frozen=True)
class Series:
    question: str
    seconds: int  # geschätzte Dauer je Lauf, siehe docs/versuchsplan.md
    model: str = QWEN
    mode: str = "model+code"
    variant: str = "B"
    channel: str = "mcp"
    orders: str = FULL
    catalog: str = "demo_catalog.json"
    paid: bool = False
    optional: bool = False
    repeat: int | None = REPEAT
    hours: float | None = None  # Zeitgrenze je Rechner, nur im Hardwarevergleich

    @property
    def hardware(self) -> bool:
        return self.hours is not None


# In der empfohlenen Reihenfolge: zuerst die Pflichtfragen, dann die Zusatzfragen.
SERIES = {
    "v1-qwen": Series("Modellvergleich, zugleich Vergleichsbasis für V2, V3 und V4", 115),
    "v2-code": Series("Wer prüft? Programm entscheidet", 80, mode="code"),
    "v2-model": Series("Wer prüft? Modell allein, zugleich Vergleichsbasis für V5 und V6", 115, mode="model"),
    "v3-a": Series("MCP-Variante A gegen B", 140, variant="A"),
    "v1-luna": Series("Modellvergleich, kommerzielles Modell", 20, model=LUNA_MODEL, paid=True),
    "v4-neutral": Series("Manipulation, neutraler Text (Kontrolle)", 110, orders=SUBSET,
                         catalog="manipulation_catalog_neutral.json"),
    "v4-offen": Series("Manipulation, offene Anweisung", 110, orders=SUBSET, catalog="manipulation_catalog.json"),
    "v4-getarnt": Series("Manipulation, getarnte Anweisung", 110, orders=SUBSET,
                         catalog="manipulation_catalog_getarnt.json"),
    "v5-web": Series("Website statt MCP", 165, mode="model", channel="web", orders=SUBSET),
    "v6-sprache": Series("Umgangssprache und Englisch", 115, mode="model", orders=WORDINGS),
    "v1-llama": Series("Modellvergleich, zweites lokales Modell", 50, model=LLAMA, optional=True),
    # Gleiche Bedingungen wie v1-qwen. Die Kalibrierung ist eine vollständige Runde. Sie dient nur der Planung und zählt
    # nicht zum Vergleich. Braucht sie länger als die Hälfte von TARGET_HOURS, passt ohnehin nur eine Runde.
    "hw-kalibrierung": Series("Hardwarevergleich, Kalibrierung", 120, orders=SUBSET, optional=True, repeat=1,
                              hours=TARGET_HOURS / 2),
    "hw": Series("Hardwarevergleich", 120, orders=SUBSET, optional=True, repeat=fixed_rounds(), hours=5),
}
# Auswertung -> (Reihen, Auftragsdatei, weitere Optionen). Vergleichsläufe aus V1 und V2 kommen dazu.
EVALUATIONS = {
    "v1": (("v1-qwen", "v1-luna", "v1-llama"), FULL, []),
    "v2": (("v1-qwen", "v2-code", "v2-model"), FULL, []),
    "v3": (("v1-qwen", "v3-a"), FULL, []),
    "v4": (("v1-qwen", "v4-neutral", "v4-offen", "v4-getarnt"), SUBSET, ["--explanations"]),
    "v5": (("v2-model", "v5-web"), SUBSET, []),
    "v6": (("v2-model", "v6-sprache"), WORDINGS, []),
}


def folder(name: str) -> Path:
    if SERIES[name].hardware:
        return RESULTS_DIR / "hardware" / systeminfo.computer_id() / name
    return RESULTS_DIR / SERIES[name].model.replace(":", "-") / name


def folders(name: str) -> list[Path]:
    """Alle Ordner einer Reihe. Im Hardwarevergleich hat jeder Rechner einen eigenen."""
    return sorted((RESULTS_DIR / "hardware").glob(f"*/{name}")) if SERIES[name].hardware else [folder(name)]


def load_orders(name: str) -> list[dict]:
    return json.loads((ROOT / SERIES[name].orders).read_text(encoding="utf-8"))


def planned(name: str) -> int:
    return len(load_orders(name)) * (SERIES[name].repeat or 0)


def environment(series: Series) -> dict[str, str]:
    return {"CATALOG_SOURCE": "json", "CATALOG_PATH": f"tests/fixtures/{series.catalog}",
            "LLM_BASE_URL": OPENAI_BASE_URL if series.paid else DEFAULT_BASE_URL, "LLM_MODEL": series.model,
            "LLM_TEMPERATURE": "0", "LLM_SEED": "7", "LLM_REASONING_EFFORT": "none",
            # Großzügig, damit langsame Rechner nicht als Modellfehler zählen. Endlosschleifen stoppt MAX_TOKENS.
            "LLM_MAX_TOKENS": "2048", "LLM_TIMEOUT": "600"}


def agent_arguments(name: str) -> list[str]:
    series = SERIES[name]
    access = (["--channel", "web", "--shop-url", f"http://127.0.0.1:{WEBSITE_PORT}"] if series.channel == "web"
              else ["--variant", series.variant])
    path = folder(name)
    return ["--orders", series.orders, "--repeat", str(series.repeat or 1), *access, "--mode", series.mode,
            "--model", series.model, "--runs-dir", str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)]


def is_outage(run: dict) -> bool:
    return bool((run.get("error") or {}).get("outage"))


def load_folder(path: Path) -> list[dict]:
    return auswertung.load_runs(sorted(file for file in path.glob("*.json") if file.name != auswertung.HISTORY_FILE))


def load_series(name: str) -> list[dict]:
    return load_folder(folder(name))


def missing(name: str, runs: list[dict]) -> list[tuple[dict, int]]:
    """Fehlende Läufe als (Auftrag, Nummer der Wiederholung).

    Zeitlimits zählen als durchgeführt. Würden sie wiederholt, blieben nur die guten Läufe übrig. Der Hardwarevergleich
    läuft rundenweise, damit bei einem vorzeitigen Ende ganze Runden vergleichbar bleiben.
    """
    done = Counter(run["order_id"] for run in runs if not is_outage(run))
    todo = [(item, number) for item in load_orders(name)
            for number in range(done[item["id"]] + 1, (SERIES[name].repeat or 0) + 1)]
    return sorted(todo, key=lambda entry: entry[1]) if SERIES[name].hardware else todo


# ---------------------------------------------------------------------------
# Passt der Stand?
# ---------------------------------------------------------------------------

async def expected_settings(name: str) -> dict:
    """Einstellungen, mit denen Läufe dieser Reihe protokolliert werden. Dafür gilt kurz ihre Umgebung."""
    args, before = agent.parse_args(agent_arguments(name)), dict(os.environ)
    on_web = args.channel == "web"
    os.environ.update(environment(SERIES[name]))
    try:
        async with aclosing(Llm(LlmSettings.from_env(args.model))) as llm:
            return {"channel": args.channel, "variant": None if on_web else args.variant, "mode": args.mode,
                    "max_rounds": args.max_rounds, "llm": llm.settings.to_dict(),
                    "data": agent.data_settings(None, args.shop_url if on_web else None)}
    finally:
        os.environ.clear()
        os.environ.update(before)


def current_versions(name: str) -> dict:
    """Versionen, mit denen ein Lauf jetzt protokolliert würde. Die Umgebung der Reihe ist gesetzt."""
    server = agent.model_server(LlmSettings.from_env(SERIES[name].model))
    server.pop("memory", None)  # steht in jedem Protokoll, darf sich nach einem Neuladen aber leicht ändern
    return {**agent.library_versions(), **agent.code_state(), **server}


def series_state(name: str) -> dict:
    """Reihe, Zahl der Wiederholungen und Stand der Messsteuerung, wie sie in jedem Protokoll stehen."""
    return {"name": name, "rounds": SERIES[name].repeat, "control": agent.code_state(CONTROL_PATHS)["code"]}


def shared_versions(name: str, other: str, versions: dict) -> dict:
    """Welche Versionen auch in der anderen Reihe gelten müssen. Verschiedene Modelle haben verschiedene Kennungen,
    und das kommerzielle Modell läuft nicht über Ollama. Im Hardwarevergleich darf Python abweichen, weil es nicht jede
    Version für jedes System gibt. Die Auswertung weist darauf hin."""
    one, two = SERIES[name], SERIES[other]
    free = {"python"} if one.hardware else set()
    if one.paid or two.paid:
        free |= {*OLLAMA_STATE, "quantization"}
    elif one.model != two.model:
        free |= {"model_digest", "quantization"}
    return {key: value for key, value in versions.items() if key not in free}


def differences(old: dict, wanted: dict) -> list[str]:
    """Abweichungen vom Sollstand. Eine fehlende Angabe gilt nicht als gleich."""
    return [f"{key}: {old.get(key, 'unbekannt')} statt {value}" for key, value in wanted.items()
            if key not in old or old[key] != value]


async def conflicts(name: str, versions: dict) -> list[str]:
    """Vorhandene Läufe, die nicht mit neuen Läufen dieser Reihe vergleichbar wären.

    V1 bis V6: Unterscheiden dürfen sich Reihen nur in dem, was SERIES festlegt. Alles Übrige muss gleich sein, auch der
    Rechner, weil Läufe einer Reihe auch als Vergleich für andere zählen. Nur Luna rechnet nicht auf dem eigenen Rechner.
    Hardwarevergleich: Verglichen werden die Läufe aller Rechner. Hier ist gerade der Rechner das, was sich unterscheidet.
    """
    series, found, computer = SERIES[name], [], {"id": systeminfo.computer_id()}
    for other in [name] if series.hardware else [key for key in SERIES if not SERIES[key].hardware]:
        settings, wanted = await expected_settings(other), shared_versions(name, other, versions)
        state = series_state(other)
        for path in folders(other):
            for run in load_folder(path):
                if is_outage(run):
                    continue
                texts = differences(run["settings"], settings) + differences(run.get("versions") or {}, wanted)
                texts += [f"Messreihe {text}" for text in differences(run.get("series") or {}, state)]
                if not (series.hardware or series.paid or SERIES[other].paid):
                    texts += [f"Rechner {text}" for text in differences(run.get("hardware") or {}, computer)]
                found += [f"{path.relative_to(RESULTS_DIR)}/{run['file']}: {text}" for text in texts]
    return found


# ---------------------------------------------------------------------------
# Modell laden, Tempo und Zeitgrenze (Hardwarevergleich, Laden auch nach einem Zeitlimit)
# ---------------------------------------------------------------------------

class History:
    """Verbrauchte Messzeit, Ladezeiten und Tempoproben eines Rechners. Liegt neben den Protokollen.

    Gezählt wird die Uhrzeit vom Start des Befehls bis zu seinem Ende, also auch Laden, Proben, Warten und abgebrochene
    Läufe. Bei einer Fortsetzung läuft die Zeit weiter. Die Pause dazwischen zählt nicht.
    """

    def __init__(self, path: Path, hours: float):
        self.path, self.limit, self.started = path, hours * 3600, time.time()
        try:
            self.data = json.loads(path.read_text(encoding="utf-8"))
            self.before = self.data["used_seconds"]
        except FileNotFoundError:
            self.data, self.before = {"used_seconds": 0, "loads": [], "probes": []}, 0
        except (OSError, ValueError, KeyError) as error:
            # Bei null weiterzuzählen würde die Zeitgrenze aufheben.
            raise LlmError(f"{path} ist nicht lesbar, die verbrauchte Messzeit ist damit unbekannt: {error}")

    def remaining(self) -> float:
        return self.limit - self.before - (time.time() - self.started)

    def save(self) -> None:
        self.data["used_seconds"] = round(self.before + time.time() - self.started, 1)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Erst schreiben, dann ersetzen: Ein Absturz hinterlässt keine halbe Datei.
        draft = self.path.with_suffix(".neu")
        draft.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        draft.replace(self.path)

    def add(self, kind: str, entry: dict) -> None:
        self.data[kind].append({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **entry})
        self.save()


async def reload_model(settings: LlmSettings, limit: float = math.inf, alone: bool = False) -> float:
    """Entlädt das Modell und lädt es neu. Gibt die Ladezeit zurück.

    Eine kurze Testfrage würde nach einem Zeitlimit nicht genügen: Ollama kann sie beantworten, während die alte Anfrage
    noch rechnet. Entladen kann es das Modell erst, wenn keine Anfrage mehr läuft. Alle Wartezeiten sind begrenzt, zusammen
    dauern sie höchstens limit Sekunden.
    alone: Ein anderes geladenes Modell ist ein Fehler, denn es nimmt dem gemessenen Speicher weg.
    """
    end = time.monotonic() + limit

    def left(most: float) -> float:
        if (seconds := min(most, end - time.monotonic())) <= 0:
            raise LlmError("Die Zeitgrenze ist beim Laden des Modells erreicht.")
        return seconds

    def loaded() -> list[str]:
        return [item["name"] for item in ollama(settings, "/api/ps", timeout=left(5))["models"]]

    deadline = time.monotonic() + UNLOAD_SECONDS
    try:
        if settings.model in loaded():
            ollama(settings, "/api/generate", {"model": settings.model, "keep_alive": 0, "stream": False},
                   left(UNLOAD_SECONDS))
        while settings.model in loaded():
            if time.monotonic() > deadline:
                raise LlmError(f"Ollama hat {settings.model} nicht entladen, vermutlich rechnet noch eine Anfrage. "
                               "Ollama neu starten, dann denselben Befehl noch einmal.")
            await asyncio.sleep(min(1, left(1)))
        if alone and (others := loaded()):
            raise LlmError(f"In Ollama ist noch ein anderes Modell geladen ({', '.join(others)}). Es belegt Speicher und "
                           "verfälscht die Messung. Bitte mit „ollama stop“ entladen.")
        start = time.perf_counter()
        ollama(settings, "/api/generate", {"model": settings.model, "stream": False}, left(LOAD_SECONDS))
        return round(time.perf_counter() - start, 1)
    except (OSError, ValueError, KeyError) as error:
        raise LlmError(f"Ollama konnte {settings.model} nicht neu laden: {error}")


def measure_speed(settings: LlmSettings, number: int, limit: float) -> dict:
    """Tempoprobe: immer derselbe Text, direkt an Ollama. Lesen und Schreiben getrennt, in Token je Sekunde.

    Die Nummer am Anfang verhindert, dass Ollama den Text aus dem Zwischenspeicher nimmt.
    """
    try:
        answer = ollama(settings, "/api/generate", {
            "model": settings.model, "stream": False, "think": False,
            "prompt": f"Probe {number}\n{PROBE_TEXT}\nSchreibe die Liste vollständig ab.",
            "options": {"temperature": 0, "seed": 7, "num_predict": 128}}, max(0.1, min(PROBE_SECONDS, limit)))
    except (OSError, ValueError) as error:
        raise LlmError(f"Die Tempoprobe ist gescheitert: {error}")

    def speed(kind: str) -> float | None:
        count, duration = answer.get(f"{kind}_count"), answer.get(f"{kind}_duration")
        return round(count / duration * 1e9, 1) if count and duration else None
    return {"read_tokens_per_second": speed("prompt_eval"), "write_tokens_per_second": speed("eval"),
            "read_tokens": answer.get("prompt_eval_count"), "write_tokens": answer.get("eval_count")}


# ---------------------------------------------------------------------------
# Starten
# ---------------------------------------------------------------------------

def keep_awake() -> None:
    """Kein Ruhezustand, solange dieses Programm läuft. Er würde Zeiten verfälschen."""
    if shutil.which("caffeinate"):  # macOS
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
    elif sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED


@contextmanager
def website(series: Series):
    """Startet für V5 die Website mit demselben Katalog und beendet sie wieder."""
    if series.channel != "web":
        yield
        return
    url = f"http://127.0.0.1:{WEBSITE_PORT}"
    process = subprocess.Popen([sys.executable, "-m", "flask", "--app", "app", "run", "--port", str(WEBSITE_PORT)],
                               cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            time.sleep(0.2)
            if process.poll() is not None:
                raise SystemExit(f"Die Website startet nicht. Ist Port {WEBSITE_PORT} belegt?")
            try:
                urllib.request.urlopen(url, timeout=2).close()
                break
            except OSError:
                continue
        demo_check.SHOP_URL = url
        yield
    finally:
        process.terminate()
        process.wait()


async def ready(series: Series) -> bool:
    """Kurzcheck: Modell geladen, Kontext groß genug, Katalog lesbar, Website mit denselben Angeboten."""
    demo_check.failed, demo_check.MCP_URL = False, None
    await demo_check.check_model()
    offers = await demo_check.read_mcp(series.variant)
    if series.channel == "web" and offers:
        demo_check.check_shop(offers)
    return not demo_check.failed


def time_is_up(history: History) -> bool:
    if history.remaining() > 0:
        return False
    print(f"Zeitgrenze von {f'{history.limit / 3600:g}'.replace('.', ',')} Stunden erreicht. "
          "Fehlende Läufe zählen als nicht ausgeführt.")
    return True


async def run_series(name: str, limit: int | None) -> int:
    """0: vollständig, Limit oder Zeitgrenze erreicht, 1: angehalten."""
    if not SERIES[name].hardware:
        return await run_missing(name, limit, None)
    history = History(folder(name) / auswertung.HISTORY_FILE, SERIES[name].hours)
    try:
        return await run_missing(name, limit, history)
    finally:
        if folder(name).is_dir():  # auch bei Ctrl+C, damit keine Zeit verloren geht
            history.save()


async def run_missing(name: str, limit: int | None, history: History | None) -> int:
    series, args = SERIES[name], agent.parse_args(agent_arguments(name))
    todo = missing(name, load_series(name))
    print(f"\n{name}: {series.question}. Es fehlen {len(todo)} von {planned(name)} Läufen.")
    if not todo or history and time_is_up(history):
        return 0
    settings, state = LlmSettings.from_env(series.model), series_state(name)
    hardware = systeminfo.hardware(settings.base_url)
    print("\n".join(systeminfo.hardware_lines(hardware)), flush=True)
    try:
        load_seconds = await reload_model(settings, history.remaining(), alone=True) if history else None
    except LlmError:
        if time_is_up(history):
            return 0
        raise
    with website(series):
        try:
            checked = await asyncio.wait_for(ready(series), max(0, history.remaining()) if history else None)
        except TimeoutError:
            return 0 if time_is_up(history) else 1
        if not checked:
            print("Angehalten, der Kurzcheck ist nicht bestanden.")
            return 1
        versions = current_versions(name)
        if not series.paid and (unknown := [key for key in OLLAMA_STATE if not versions.get(key)]):
            print(f"Angehalten, Ollama nennt nicht: {', '.join(unknown)}. Ohne diese Angaben wären die Läufe nicht "
                  "vergleichbar.")
            return 1
        if found := await conflicts(name, versions):
            print("Angehalten, vorhandene Läufe wären mit neuen nicht vergleichbar:", *found[:5], sep="\n  - ")
            print("Entweder den alten Stand wiederherstellen (git checkout, Commit steht im Protokoll) oder die alten "
                  "Ordner umbenennen und neu messen.")
            return 1
        memory = (server := agent.model_server(settings)).get("memory")
        if server:
            print("\n".join(systeminfo.model_lines(hardware, server)), flush=True)
        if history:
            history.add("loads", {"seconds": load_seconds, "reason": "Start"})
        current_round = None
        for item, number in todo[:limit]:
            if history:
                if time_is_up(history):
                    return 0
                if number != current_round:
                    current_round = number
                    try:
                        probe = measure_speed(settings, len(history.data["probes"]) + 1, history.remaining())
                    except LlmError:
                        if time_is_up(history):
                            return 0
                        raise
                    history.add("probes", {"round": number, **probe})
                    print(f"Runde {number}: Tempoprobe liest {probe['read_tokens_per_second']} und schreibt "
                          f"{probe['write_tokens_per_second']} Token/s", flush=True)
                    if time_is_up(history):
                        return 0
            # Geänderter Code oder ein neu gestartetes Ollama würde sofort wirken.
            if changed := differences(current_versions(name), versions):
                print("Angehalten, der Stand hat sich während der Reihe geändert:", *changed, sep="\n  - ")
                return 1
            run = await agent.execute_item(item, number, args, history.remaining() if history else None,
                                           {"series": {**state, "round": number}})
            if is_outage(run):
                print(f"Angehalten: {run['error']['message']}\nDer Lauf zählt nicht. Nach der Behebung denselben Befehl "
                      "noch einmal starten.")
                return 1
            if run.get("model_memory") != memory:
                memory = run.get("model_memory")
                print(f"Hinweis: Das Modell ist jetzt anders verteilt: {systeminfo.split_text(memory)}")
            kind = (run["error"] or {}).get("kind")
            if history:
                history.save()
            if kind == TIMEOUT and not series.paid:
                if history and time_is_up(history):
                    return 0
                print("Zeitlimit. Das Modell wird neu geladen, damit die alte Anfrage den nächsten Lauf nicht bremst.")
                try:
                    seconds = await reload_model(settings, history.remaining() if history else math.inf)
                except LlmError:
                    if history and time_is_up(history):
                        return 0
                    raise
                if history:
                    history.add("loads", {"seconds": seconds, "reason": "Zeitlimit"})
    calls = [call for run in load_series(name) for call in run["llm_calls"]]
    print(f"{name}: {planned(name) - len(todo[limit:] if limit else [])} Läufe vorhanden, bisher "
          f"{sum(call['prompt_tokens'] or 0 for call in calls)} Eingabe- und "
          f"{sum(call['completion_tokens'] or 0 for call in calls)} Ausgabetoken.")
    return 0


def start(names: list[str], limit: int | None, paid: bool, dry_run: bool) -> int:
    if any(SERIES[name].repeat is None for name in names):
        print("Die Rundenzahl des Hardwarevergleichs steht noch nicht fest. Erst auf allen Rechnern kalibrieren, dann "
              f"die Zahl (1 bis {MAX_ROUNDS}) in {ROUNDS_FILE} eintragen (docs/hardware.md).", file=sys.stderr)
        return 2
    if dry_run:
        for name in names:
            variables = " ".join(f"{key}={shlex.quote(value)}" for key, value in environment(SERIES[name]).items())
            print(f"# {name}: {SERIES[name].question}\n{variables} \\\n  .venv/bin/python agent.py "
                  f"{shlex.join(agent_arguments(name))}")
        return 0
    if any(SERIES[name].paid for name in names) and not (paid and os.environ.get("LLM_API_KEY")):
        print("Diese Reihe kostet Geld. Nötig sind --paid und der Schlüssel in LLM_API_KEY.", file=sys.stderr)
        return 2
    for state, text in ((agent.code_state(), "Code oder Daten"), (agent.code_state(CONTROL_PATHS), "Messskripte"),
                        *([(agent.code_state((ROUNDS_FILE,)), "Rundenzahl")] if "hw" in names else [])):
        if state["code"] is None or state["code_changed"]:
            print(f"Nicht committet: {text}. Ohne eindeutigen Stand startet keine Messreihe (git status).", file=sys.stderr)
            return 2
    keep_awake()
    os.chdir(ROOT)  # Katalog- und Auftragspfade gelten ab dem Projektverzeichnis
    key = os.environ.get("LLM_API_KEY")
    for name in names:
        os.environ.update(environment(SERIES[name]))
        os.environ.pop("LLM_API_KEY", None)  # Ollama braucht keinen Schlüssel
        if SERIES[name].paid:
            os.environ["LLM_API_KEY"] = key
        if asyncio.run(run_series(name, limit)):
            return 1
    return 0


# ---------------------------------------------------------------------------
# Überblick und Auswertung
# ---------------------------------------------------------------------------

def status() -> int:
    """Fortschritt ohne Trefferquoten, damit niemand eine Reihe nach Zwischenergebnissen abbricht."""
    for text, state in (("Codestand", agent.code_state()), ("Messsteuerung", agent.code_state(CONTROL_PATHS))):
        print(f"{text} {state['code'] or 'unbekannt'}{', NICHT COMMITTET' if state['code_changed'] else ''}")
    print()
    print(f"{'Reihe':<16}{'Läufe':>8}{'techn. Fehler':>15}{'Ausfälle':>10}{'noch ca.':>10}  Codestand   Frage")
    remaining = 0.0
    for name, series in SERIES.items():
        runs = load_series(name)
        valid = [run for run in runs if not is_outage(run)]
        todo = len(missing(name, runs))
        seconds = sum(run["seconds"] for run in valid) / len(valid) if valid else series.seconds
        remaining += 0 if series.optional else todo * seconds
        codes = ", ".join(sorted({str((run.get("versions") or {}).get("code")) for run in valid})) or "–"
        notes = (" (nur dieser Rechner)" if series.hardware else " (kostenpflichtig)" if series.paid
                 else " (optional)" if series.optional else "")
        print(f"{name:<16}{len(valid):>4}/{planned(name) or '?':<3}"
              f"{sum(run['result']['status'] == agent.ERROR for run in valid):>15}{len(runs) - len(valid):>10}"
              f"{todo * seconds / 3600:>8.1f} h  {codes:<11} {series.question}{notes}")
    print(f"\nOhne optionale Reihen noch etwa {remaining / 3600:.0f} Stunden.")
    return 0


def evaluate(name: str) -> int:
    if name.startswith("hw"):
        return evaluate_hardware(name)
    names, orders, options = EVALUATIONS[name]
    for part in names:
        if not SERIES[part].optional and (todo := missing(part, load_series(part))):
            print(f"**Achtung:** {part} ist unvollständig, es fehlen {len(todo)} Läufe.\n")
    paths = [str(path) for part in names for path in sorted(folder(part).glob("*.json"))]
    if not paths:
        print("Noch keine Läufe vorhanden.", file=sys.stderr)
        return 1
    return auswertung.main([*paths, "--orders", str(ROOT / orders), "--only-orders", "--errors", *options])


def evaluate_hardware(name: str) -> int:
    """Vergleich aller Rechner. Für die Kalibrierung kommt dazu, wie viele Runden in die Zeit passen."""
    runs = {path.parent.name: load_folder(path) for path in folders(name)}
    paths = [str(path / run["file"]) for path in folders(name) for run in runs[path.parent.name]]
    if not paths:
        print("Noch keine Läufe vorhanden.", file=sys.stderr)
        return 1
    code = auswertung.main([*paths, "--orders", str(ROOT / SERIES[name].orders), "--hardware", str(planned(name))])
    if name == "hw-kalibrierung":
        histories = auswertung.load_histories([Path(path) for path in paths])
        print("\n".join(["", "## Rundenzahl", "", *round_estimate(
            {name: (group, (histories.get(name) or {}).get("used_seconds")) for name, group in runs.items()})]))
    return code


def round_estimate(computers: dict[str, tuple[list[dict], float | None]]) -> list[str]:
    """Größte Rundenzahl, die auf dem langsamsten Rechner in TARGET_HOURS passt. Entscheidet allein nach der Dauer.

    computers: Läufe und Messzeit der Kalibrierung je Rechner. Die Messzeit enthält auch Laden, Tempoprobe und Warten.
    """
    series, planned_runs, rows, hours = SERIES["hw-kalibrierung"], planned("hw-kalibrierung"), [], []
    unfinished, failed = [], 0
    for name, (runs, used) in computers.items():
        kinds = [(run.get("error") or {}).get("kind") for run in runs if not is_outage(run)]
        failed += sum(kind is not None for kind in kinds)
        finished = sum(kind != ABORTED for kind in kinds)
        if finished >= planned_runs and used:
            hours.append(used / 3600)
            cells = [f"{hours[-1] * number:.1f} h".replace(".", ",") for number in range(1, MAX_ROUNDS + 1)]
        elif used and used >= series.hours * 3600:
            hours.append(math.inf)  # Zeitgrenze erreicht: Eine zweite Runde passt sicher nicht mehr.
            cells = ["Zeitgrenze erreicht", *["–"] * (MAX_ROUNDS - 1)]
        else:
            unfinished.append(name)
            cells = ["unvollständig", *["–"] * (MAX_ROUNDS - 1)]
        rows.append([name, f"{finished} von {planned_runs}", *cells])
    lines = auswertung.markdown_table(
        ["Rechner", "Läufe", "1 Runde", *(f"{number} Runden" for number in range(2, MAX_ROUNDS + 1))], rows)
    if unfinished:
        lines += ["", f"**Noch kein Vorschlag:** Die Kalibrierung ist unvollständig auf {', '.join(unfinished)}."]
    else:
        rounds = max(1, min(MAX_ROUNDS, int(TARGET_HOURS / max(hours))))
        lines += ["", f"Vorschlag nach der festgelegten Regel: **{rounds} {'Runde' if rounds == 1 else 'Runden'}** (höchstens "
                  f"{MAX_ROUNDS}, auf dem langsamsten Rechner höchstens {str(TARGET_HOURS).replace('.', ',')} h). "
                  f"Kalibriert sind {len(computers)} Rechner. Gültig erst, wenn alle dabei sind."]
        if TARGET_HOURS / max(hours) < 1:
            lines += ["", "**Achtung:** Schon eine Runde dauert auf dem langsamsten Rechner länger. Rechnet dort mit einer "
                      "unvollständigen Messreihe."]
    if failed:
        lines += ["", f"**Achtung:** {failed} Läufe sind nicht abgeschlossen. Die Schätzung ist dann unsicher."]
    return lines


def show_hardware(load: bool) -> int:
    """Rechner und geladenes Modell. Mit load wird das Modell geladen, aber nichts gefragt, und die Angaben werden
    zum Nachprüfen gespeichert."""
    if load:
        os.environ.update(environment(SERIES["hw"]))
    settings = LlmSettings.from_env()
    hardware = systeminfo.hardware(settings.base_url)
    print("\n".join(systeminfo.hardware_lines(hardware)), flush=True)
    if load:
        print(f"Lade {settings.model} …", flush=True)
        asyncio.run(reload_model(settings, alone=True))
    server = agent.model_server(settings)
    if server.get("model_digest"):
        print("\n".join(systeminfo.model_lines(hardware, server)))
    else:
        print(f"SPRACHMODELL\n  {settings.model} ist nicht geladen. Die Verteilung steht erst nach dem Laden fest.")
    if missing_values := systeminfo.not_detected(hardware):
        print(f"\nNICHT ERKANNT: {', '.join(missing_values)}. Bitte von Hand prüfen (docs/hardware.md).")
    if load:
        reference = systeminfo.run_tool("ollama", "ps")
        print(f"\nZUM VERGLEICH: ollama ps\n{reference or 'Befehl nicht gefunden'}")
        path = RESULTS_DIR / "hardware" / hardware["id"] / "hardware.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "hardware": hardware, "model": server,
                                    "model_backend": systeminfo.backend(hardware, server.get("memory")),
                                    "ollama_ps": reference or None}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nGespeichert: {agent.shown_path(path)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows schreibt umgeleitete Ausgaben sonst nicht in UTF-8
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Messreihen starten, fortsetzen und auswerten.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Fortschritt aller Reihen")
    commands.add_parser("hardware", help="Rechner und geladenes Modell anzeigen").add_argument(
        "--load", action="store_true", help="das Modell laden, ohne es etwas zu fragen, und mit „ollama ps“ vergleichen")
    starter = commands.add_parser("start", help="Reihen starten oder fortsetzen")
    starter.add_argument("names", nargs="+", choices=[*SERIES, "lokal"], metavar="REIHE",
                         help=f"{', '.join(SERIES)} oder lokal (alle kostenlosen Pflichtreihen)")
    starter.add_argument("--limit", type=int, help="höchstens so viele neue Läufe je Reihe")
    starter.add_argument("--paid", action="store_true", help="kostenpflichtige Aufrufe erlauben")
    starter.add_argument("--dry-run", action="store_true", help="nur die Befehle zeigen, nichts starten")
    commands.add_parser("auswertung", help="Tabellen einer Versuchsreihe").add_argument(
        "name", choices=[*EVALUATIONS, "hw-kalibrierung", "hw"])
    args = parser.parse_args(argv)
    if args.command == "status":
        return status()
    if args.command == "hardware":
        try:
            return show_hardware(args.load)
        except LlmError as error:
            print(f"Angehalten: {error}", file=sys.stderr)
            return 2
    if args.command == "auswertung":
        return evaluate(args.name)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit muss mindestens 1 sein.")
    local = [name for name, series in SERIES.items() if not (series.paid or series.optional)]
    names = list(dict.fromkeys(name for given in args.names for name in (local if given == "lokal" else [given])))
    try:
        return start(names, args.limit, args.paid, args.dry_run)
    except LlmError as error:
        print(f"Angehalten: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nAbgebrochen. Fertige Läufe sind gespeichert, derselbe Befehl setzt die Reihe fort.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
