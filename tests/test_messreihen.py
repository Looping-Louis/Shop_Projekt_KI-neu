"""Tests für scripts/messreihen.py: echter MCP-Server, simuliertes Sprachmodell, Protokolle in einem Testordner."""

import asyncio
import contextlib
import io
import json
import os
import signal
import sys
import tempfile
import time
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import agent
from agent_llm import OUTAGE, TIMEOUT, LlmError, LlmSettings
from test_agent import FakeLlm, raw_policy

ROOT = Path(agent.__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
import messreihen  # noqa: E402

STATE = {"code": "abc1234567", "code_changed": False}
NAME = "v2-code"


class Model(FakeLlm):
    """Simuliertes Modell mit den Einstellungen, die messreihen.py setzt."""

    fail_after: int | None = None  # so viele Läufe gelingen, danach ist das Modell weg
    time_out: set[int] = set()  # diese Läufe enden im Zeitlimit
    runs = 0

    def __init__(self, settings: LlmSettings):
        super().__init__(raw_policy(product_name="Nuvora Slim 10"))
        self.settings = settings

    async def chat_json(self, phase, messages, schema):
        if Model.fail_after is not None and Model.runs >= Model.fail_after:
            raise LlmError("Das Sprachmodell ist nicht erreichbar.", OUTAGE)
        Model.runs += 1
        if Model.runs in Model.time_out:
            raise LlmError("Das Modell hat nicht geantwortet.", TIMEOUT)
        if phase == "entscheiden":  # Das Programm findet danach das richtige Angebot.
            return {"result": "no_match", "offer_id": None, "total_price_eur": None, "delivery_days_max": None,
                    "explanation": "Kein passendes Angebot."}
        return await super().chat_json(phase, messages, schema)

    async def aclose(self):
        pass


class Ollama:
    """Simulierte Schnittstelle von Ollama: merkt sich, was geladen ist und was angefragt wurde."""

    def __init__(self):
        self.loaded, self.busy, self.requests = {"qwen3.5:9b"}, False, []

    def __call__(self, settings, path, body=None, timeout=5):
        if path == "/api/ps":
            return {"models": [{"name": name} for name in sorted(self.loaded)]}
        self.requests.append("entladen" if body.get("keep_alive") == 0 else "Probe" if "prompt" in body else "laden")
        if self.requests[-1] == "entladen":
            self.loaded -= set() if self.busy else {body["model"]}  # eine laufende Anfrage hält das Modell im Speicher
        else:
            self.loaded.add(body["model"])
        return {"prompt_eval_count": 900, "prompt_eval_duration": 9 * 10**9, "eval_count": 128, "eval_duration": 8 * 10**9}


class MessreihenTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.results = Path(directory.name)
        Model.fail_after, Model.runs, Model.time_out = None, 0, set()
        self.ollama, self.computer = Ollama(), "rechner-a"
        self.states = {messreihen.CONTROL_PATHS: {"code": "mess1", "code_changed": False}}  # sonst gilt STATE
        orders = [{"id": name, "order": "Nuvora Slim 10", "expected_offer_id": "PB-006-A1"} for name in ("T01", "T02")]
        self.server = {"ollama": "1", "model_digest": "abc", "context_length": 16384}
        start_dir = os.getcwd()
        self.addCleanup(os.chdir, start_dir)
        for patcher in (
            patch.dict(os.environ, {"LLM_TEMPERATURE": "0.9", "CATALOG_SOURCE": "mongodb", "LLM_API_KEY": "geheim"}),
            patch.object(messreihen, "RESULTS_DIR", self.results),
            patch.object(messreihen, "load_orders", lambda name: orders),
            patch.object(messreihen, "ready", AsyncMock(return_value=True)),
            patch.object(messreihen.shutil, "which", return_value=None),
            patch.object(messreihen, "Llm", Model), patch.object(agent, "Llm", Model),
            patch.object(agent, "model_server", self.model_server),
            patch.object(agent, "code_state", lambda paths=agent.CODE_PATHS: dict(self.states.get(paths, STATE))),
            patch.object(messreihen, "ollama", self.ollama),
            patch.object(messreihen.systeminfo, "computer_id", lambda: self.computer),
            patch.object(messreihen.systeminfo, "hardware", self.hardware),
            patch.dict(messreihen.SERIES, {"hw": replace(messreihen.SERIES["hw"], repeat=2)}),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def hardware(self, base_url: str) -> dict:
        return {"id": self.computer, "system": "Test", "machine": "x", "cpu": self.computer, "cores": 1, "threads": 1,
                "ram_gb": 16.0, "ram_free_gb": 8.0, "vram_free_gb": None, "unified_memory": False, "gpus": [],
                "power": None, "model_host": messreihen.systeminfo.model_host(base_url)}

    def history(self) -> dict:
        return json.loads((messreihen.folder("hw") / "verlauf.json").read_text(encoding="utf-8"))

    def model_server(self, settings: LlmSettings) -> dict:
        return dict(self.server) if ":11434" in settings.base_url else {}

    def call(self, *arguments) -> tuple[int, str]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = messreihen.main(list(arguments))
        return code, output.getvalue()

    def protocols(self, name: str = NAME) -> list[dict]:
        return messreihen.load_series(name)

    def test_series_can_be_stopped_and_continued(self):
        self.assertEqual(self.call("start", NAME, "--limit", "1")[0], 0)
        first = self.protocols()
        self.assertEqual(len(first), 1)
        self.assertIn("Es fehlen 5 von 6 Läufen", self.call("start", NAME)[1])
        runs = self.protocols()
        self.assertEqual(Counter(run["order_id"] for run in runs), {"T01": 3, "T02": 3})
        self.assertIn(first[0], runs)
        # Vollständig: Ein weiterer Start misst nichts mehr.
        self.assertEqual(self.call("start", NAME)[0], 0)
        self.assertEqual(len(self.protocols()), 6)
        self.assertNotIn("geheim", json.dumps(runs))
        self.assertEqual(runs[0]["settings"]["llm"]["temperature"], 0)
        self.assertEqual(runs[0]["settings"]["data"]["catalog_path"], "tests/fixtures/demo_catalog.json")
        self.assertEqual({key: runs[0]["versions"][key] for key in STATE | self.server}, STATE | self.server)

    def test_outage_stops_the_series_and_does_not_count(self):
        Model.fail_after = 2
        code, output = self.call("start", NAME)
        self.assertEqual(code, 1)
        self.assertIn("Angehalten", output)
        self.assertEqual([bool(run["error"]) for run in self.protocols()], [False, False, True])
        Model.fail_after = None
        self.assertEqual(self.call("start", NAME)[0], 0)
        self.assertEqual(Counter(messreihen.is_outage(run) for run in self.protocols()), {False: 6, True: 1})
        self.assertIn("6 Läufe, dazu 1 Ausfälle", self.call("auswertung", "v2")[1])

    def test_runs_from_another_state_are_not_mixed(self):
        self.assertEqual(self.call("start", NAME, "--limit", "1")[0], 0)
        path = next(messreihen.folder(NAME).glob("*.json"))
        original = json.loads(path.read_text(encoding="utf-8"))
        for change, message in (
            (lambda run: run["versions"].update(code="0000000000"), "code: 0000000000 statt abc1234567"),
            (lambda run: run["versions"].update(code_changed=True), "code_changed: True statt False"),
            (lambda run: run["versions"].update(model_digest="xyz"), "model_digest: xyz statt abc"),
            (lambda run: run["settings"].update(variant="A"), "variant: A statt B"),
        ):
            run = json.loads(json.dumps(original))
            change(run)
            path.write_text(json.dumps(run), encoding="utf-8")
            code, output = self.call("start", NAME)
            self.assertEqual((code, len(self.protocols())), (1, 1))
            self.assertIn(message, output)

    def test_other_series_may_differ_only_in_the_question(self):
        self.assertEqual(self.call("start", NAME, "--limit", "1")[0], 0)
        path = next(messreihen.folder(NAME).glob("*.json"))
        original = json.loads(path.read_text(encoding="utf-8"))
        for part, change, message in (
            ("versions", {"code": "0000000000"}, "code: 0000000000 statt abc1234567"),
            ("versions", {"model_digest": "xyz"}, "model_digest: xyz statt abc"),
            ("versions", {"model_digest": None}, "model_digest: None statt abc"),
            ("versions", {"context_length": 4096}, "context_length: 4096 statt 16384"),
            ("versions", {"ollama": "2"}, "ollama: 2 statt 1"),
            ("versions", {"openai": "0"}, "openai: 0 statt"),
            ("settings", {"llm": {**original["settings"]["llm"], "temperature": 0.7}}, "'temperature': 0.7"),
            ("settings", {"max_rounds": 3}, "max_rounds: 3 statt 8"),
        ):
            with self.subTest(change=change):
                run = {**original, part: {**original[part], **change}}
                path.write_text(json.dumps(run), encoding="utf-8")
                code, output = self.call("start", "v3-a")
                self.assertEqual((code, self.protocols("v3-a")), (1, []))
                self.assertIn(message, output)
        run = {**original, "versions": {key: value for key, value in original["versions"].items() if key != "ollama"}}
        path.write_text(json.dumps(run), encoding="utf-8")
        self.assertIn("ollama: unbekannt statt 1", self.call("start", "v3-a")[1])
        path.write_text(json.dumps(original), encoding="utf-8")
        # Modus, Variante, Kanal, Katalog und Aufträge unterscheiden sich mit Absicht.
        for name in ("v3-a", "v4-offen", "v5-web", "v6-sprache"):
            self.assertEqual(self.call("start", name, "--limit", "1")[0], 0, name)
        # Ein anderes lokales Modell hat eine andere Kennung, braucht aber denselben Kontext.
        self.server = {**self.server, "model_digest": "llama", "context_length": 4096}
        self.assertIn("context_length: 16384 statt 4096", self.call("start", "v1-llama")[1])
        self.server["context_length"] = 16384
        self.assertEqual(self.call("start", "v1-llama", "--limit", "1")[0], 0)
        with patch.dict(os.environ, {"LLM_API_KEY": "geheim"}):  # die kostenlosen Reihen haben ihn entfernt
            self.assertEqual(self.call("start", "v1-luna", "--paid", "--limit", "1")[0], 0)
        # Auch nach den anderen Modellen gilt für Qwen wieder der Stand der ersten Reihe.
        self.server["model_digest"] = "neu"
        self.assertIn("model_digest: abc statt neu", self.call("start", "v1-qwen")[1])
        self.server["model_digest"] = "abc"
        self.assertEqual(self.call("start", "v1-qwen", "--limit", "1")[0], 0)

    def test_unknown_or_changing_model_server_is_refused(self):
        self.server["model_digest"] = None
        code, output = self.call("start", NAME)
        self.assertEqual((code, self.protocols()), (1, []))
        self.assertIn("Ollama nennt nicht: model_digest", output)
        self.server["model_digest"] = "abc"
        real = agent.execute_item

        async def restarted(*args):
            run = await real(*args)
            self.server["context_length"] = 4096  # als wäre Ollama nach dem ersten Lauf neu gestartet
            return run
        with patch.object(agent, "execute_item", restarted):
            code, output = self.call("start", NAME)
        self.assertEqual((code, len(self.protocols())), (1, 1))
        self.assertIn("context_length: 4096 statt 16384", output)

    def test_timeout_counts_and_the_model_is_loaded_again(self):
        Model.time_out = {2}
        self.assertEqual(self.call("start", NAME)[0], 0)
        runs = self.protocols()
        self.assertEqual([(run["error"] or {}).get("kind") for run in runs], [None, TIMEOUT, None, None, None, None])
        self.assertEqual(self.ollama.requests, ["entladen", "laden"])
        # Ein Zeitlimit wird nicht wiederholt, sonst blieben nur die guten Läufe übrig.
        self.assertIn("Es fehlen 0 von 6", self.call("start", NAME)[1])

    def test_series_stops_when_the_old_request_never_ends(self):
        Model.time_out, self.ollama.busy = {1}, True
        with patch.object(messreihen, "UNLOAD_SECONDS", 0.2):
            code, output = self.call("start", NAME)
        self.assertEqual((code, len(self.protocols())), (2, 1))
        self.assertIn("nicht entladen", output)
        self.ollama.busy = False
        self.assertEqual(self.call("start", NAME)[0], 0)
        self.assertEqual(len(self.protocols()), 6)

    def test_other_series_must_run_on_the_same_computer(self):
        self.assertEqual(self.call("start", "v1-qwen", "--limit", "1")[0], 0)
        self.computer = "rechner-b"
        code, output = self.call("start", "v3-a")
        self.assertEqual((code, self.protocols("v3-a")), (1, []))
        self.assertIn("Rechner id: rechner-a statt rechner-b", output)
        # Luna rechnet beim Anbieter, der eigene Rechner spielt dafür keine Rolle.
        with patch.dict(os.environ, {"LLM_API_KEY": "geheim"}):
            self.assertEqual(self.call("start", "v1-luna", "--paid", "--limit", "1")[0], 0)

    def test_hardware_series_compares_computers_and_nothing_else(self):
        self.assertEqual(self.call("start", "v1-qwen", "--limit", "1")[0], 0)
        code, output = self.call("start", "hw")
        self.assertEqual(code, 0)
        self.assertIn("RECHNER rechner-a", output)
        runs = self.protocols("hw")
        self.assertEqual([run["order_id"] for run in runs], ["T01", "T02", "T01", "T02"])  # rundenweise
        self.assertEqual({run["hardware"]["id"] for run in runs}, {"rechner-a"})
        self.assertEqual(self.ollama.requests, ["entladen", "laden", "Probe", "Probe"])
        self.assertEqual([(probe["round"], probe["read_tokens_per_second"], probe["write_tokens_per_second"])
                          for probe in self.history()["probes"]], [(1, 100, 16), (2, 100, 16)])
        # Zweiter Rechner: andere Hardware ist erlaubt, ein anderer Modellstand nicht.
        self.computer, self.server = "rechner-b", {**self.server, "model_digest": "xyz"}
        code, output = self.call("start", "hw")
        self.assertEqual((code, self.protocols("hw")), (1, []))
        self.assertIn("model_digest: abc statt xyz", output)
        self.server["model_digest"] = "abc"
        self.assertEqual(self.call("start", "hw")[0], 0)
        output = self.call("auswertung", "hw")[1]
        self.assertIn("Geschwindigkeitsfaktor", output)
        self.assertIn("| rechner-b | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 4 von 4 | 4 von 4 | 4 von 4 |", output)
        self.assertNotIn("Unvollständig", output)
        # Die Läufe von Rechner B stören V1 bis V6 nicht, die weiter auf Rechner A laufen.
        self.computer = "rechner-a"
        self.assertEqual(self.call("start", "v3-a", "--limit", "1")[0], 0)

    def test_hardware_series_ends_at_the_time_limit(self):
        self.assertEqual(self.call("start", "hw", "--limit", "1")[0], 0)
        used = self.history()["used_seconds"]
        self.assertGreater(used, 0)
        path = messreihen.folder("hw") / "verlauf.json"
        path.write_text(json.dumps({**self.history(), "used_seconds": 5 * 3600 - 0.3}), encoding="utf-8")
        real = agent.run_order

        async def slow(*args, **kwargs):
            await asyncio.sleep(0)
            self.assertLessEqual(kwargs["max_seconds"], 0.3)  # der Rest der Zeit, auch nach einer Fortsetzung
            return await real(*args, **kwargs)
        with patch.object(agent, "run_order", slow):
            code, output = self.call("start", "hw")
        self.assertEqual(code, 0)
        self.assertIn("Zeitgrenze von 5 Stunden erreicht", output)
        runs = self.protocols("hw")
        self.assertLess(len(runs), 4)
        self.assertGreaterEqual(self.history()["used_seconds"], 5 * 3600 - 0.3)
        self.assertIn("**Unvollständig:** rechner-a hat", self.call("auswertung", "hw")[1])
        count = len(runs)
        self.assertEqual(self.call("start", "hw")[0], 0)  # danach startet nichts mehr
        self.assertEqual(len(self.protocols("hw")), count)

    def test_hardware_series_refuses_a_second_loaded_model(self):
        self.ollama.loaded.add("llama3.1:8b")
        code, output = self.call("start", "hw")
        self.assertEqual((code, self.protocols("hw")), (2, []))
        self.assertIn("anderes Modell geladen (llama3.1:8b)", output)

    def test_rounds_are_fixed_after_calibration(self):
        for content, rounds in (('{"runden": 4}', 4), ('\ufeff{"runden": 4}', 4), ('{"runden": null}', None), ('{"runden": 6}', None),
                                ('{"runden": "4"}', None), ('{"runden": true}', None), ("kaputt", None)):
            path = self.results / "runden.json"
            path.write_text(content, encoding="utf-8")
            with patch.object(messreihen, "ROUNDS_FILE", str(path)):
                self.assertEqual(messreihen.fixed_rounds(), rounds)
        with patch.dict(messreihen.SERIES, {"hw": replace(messreihen.SERIES["hw"], repeat=None)}):
            code, output = self.call("start", "hw")
            self.assertEqual(code, 2)
            self.assertIn("Rundenzahl", output)
            self.assertEqual(self.call("status")[0], 0)
        self.assertEqual(self.call("start", "hw-kalibrierung")[0], 0)
        self.assertEqual(self.protocols("hw"), [])  # die Kalibrierung zählt nicht zum Vergleich
        self.assertIn("Vorschlag nach der festgelegten Regel: **5 Runden**", self.call("auswertung", "hw-kalibrierung")[1])

        def estimate(*computers):
            return "\n".join(messreihen.round_estimate({str(number): ([{}] * runs, hours * 3600)
                                                        for number, (runs, hours) in enumerate(computers)}))
        # Der langsamste Rechner entscheidet, auch vier Runden sind möglich.
        for hours, rounds in ((0.3, "5 Runden"), (0.9, "5 Runden"), (1.1, "4 Runden"), (1.5, "3 Runden"),
                              (2.2, "2 Runden"), (2.3, "1 Runde")):
            self.assertIn(f"**{rounds}**", estimate((2, 0.1), (2, hours)))
        self.assertIn("**1 Runde**", estimate((2, 0.1), (1, 2.25)))  # Zeitgrenze der Kalibrierung erreicht
        output = estimate((2, 0.1), (1, 0.5))  # nur unterbrochen, die Dauer einer Runde ist noch unbekannt
        self.assertIn("Noch kein Vorschlag", output)
        self.assertNotIn("Vorschlag nach", output)

    def test_control_script_and_rounds_are_part_of_the_state(self):
        self.assertEqual(self.call("start", "hw", "--limit", "1")[0], 0)
        self.assertEqual(self.protocols("hw")[0]["series"], {"name": "hw", "rounds": 2, "control": "mess1", "round": 1})
        self.states[messreihen.CONTROL_PATHS] = {"code": "mess2", "code_changed": False}
        code, output = self.call("start", "hw")
        self.assertEqual((code, len(self.protocols("hw"))), (1, 1))
        self.assertIn("Messreihe control: mess1 statt mess2", output)
        self.states[messreihen.CONTROL_PATHS] = {"code": "mess1", "code_changed": False}
        with patch.dict(messreihen.SERIES, {"hw": replace(messreihen.SERIES["hw"], repeat=3)}):
            self.assertIn("Messreihe rounds: 2 statt 3", self.call("start", "hw")[1])
        # Nicht committete Messskripte oder Rundenzahl: kein Start.
        for paths, text in ((messreihen.CONTROL_PATHS, "Messskripte"), ((messreihen.ROUNDS_FILE,), "Rundenzahl")):
            with patch.dict(self.states, {paths: {"code": "x", "code_changed": True}}):
                code, output = self.call("start", "hw")
            self.assertEqual(code, 2)
            self.assertIn(f"Nicht committet: {text}", output)
        # Die Rundenzahl betrifft nur den Hardwarevergleich, nicht V1 bis V6.
        with patch.dict(self.states, {(messreihen.ROUNDS_FILE,): {"code": "x", "code_changed": True}}):
            self.assertEqual(self.call("start", "v1-qwen", "--limit", "1")[0], 0)

    def test_time_limit_covers_unloading_and_loading(self):
        settings = LlmSettings("http://127.0.0.1:11434/v1", "qwen3.5:9b", 0, 7, None, 600)
        self.ollama.busy = True  # Die alte Anfrage endet nie, das Entladen dürfte allein schon 120 s dauern.
        start = time.monotonic()
        with self.assertRaisesRegex(LlmError, "Zeitgrenze"):
            asyncio.run(messreihen.reload_model(settings, 0.4))
        self.assertLess(time.monotonic() - start, 2)
        # Das Laden bekommt nur, was nach dem Entladen übrig ist, nicht noch einmal die ganze Zeit.
        limits = []

        def slow(settings, path, body=None, timeout=5):
            limits.append(timeout)
            time.sleep(0.1)
            return self.ollama(settings, path, body)
        self.ollama.busy = False
        with patch.object(messreihen, "ollama", slow):
            asyncio.run(messreihen.reload_model(settings, 3))
        self.assertEqual(self.ollama.requests[-2:], ["entladen", "laden"])
        self.assertLess(limits[-1], 2.75)

    def test_time_limit_reached_while_reloading_ends_the_series_normally(self):
        self.assertEqual(self.call("start", "hw", "--limit", "1")[0], 0)
        path = messreihen.folder("hw") / "verlauf.json"
        path.write_text(json.dumps({**self.history(), "used_seconds": 5 * 3600 - 1.5}), encoding="utf-8")
        self.ollama.busy = True
        code, output = self.call("start", "hw")
        self.assertEqual((code, len(self.protocols("hw"))), (0, 1))
        self.assertIn("Zeitgrenze von 5 Stunden erreicht", output)
        # Ohne lesbare Messzeit wäre die Zeitgrenze aufgehoben. Dann startet nichts.
        path.write_text("{", encoding="utf-8")
        self.ollama.busy = False
        code, output = self.call("start", "hw")
        self.assertEqual((code, len(self.protocols("hw"))), (2, 1))
        self.assertIn("nicht lesbar", output)

    def test_hardware_check_loads_the_model_without_asking_it(self):
        self.server = {**self.server, "quantization": "Q4_K_M", "memory": {"size_gb": 8.0, "vram_gb": 8.0, "gpu_percent": 100}}
        with patch.object(messreihen.systeminfo, "run_tool", return_value="qwen3.5:9b  100% GPU"):
            code, output = self.call("hardware", "--load")
        self.assertEqual((code, self.ollama.requests), (0, ["entladen", "laden"]))
        self.assertIn("qwen3.5:9b  100% GPU", output)
        self.assertIn("NICHT ERKANNT: Stromversorgung, Grafikkarte", output)
        saved = json.loads((self.results / "hardware" / "rechner-a" / "hardware.json").read_text(encoding="utf-8"))
        self.assertEqual((saved["model"]["memory"]["gpu_percent"], saved["ollama_ps"]), (100, "qwen3.5:9b  100% GPU"))
        self.assertNotIn("geheim", json.dumps(saved))
        self.assertEqual(self.protocols("hw"), [])

    def test_hardware_command_starts_nothing(self):
        self.server = {**self.server, "quantization": "Q4_K_M", "memory": {"size_gb": 8.0, "vram_gb": 4.0, "gpu_percent": 50}}
        with patch.dict(os.environ, {"LLM_BASE_URL": "http://127.0.0.1:11434/v1"}):
            code, output = self.call("hardware")
        self.assertEqual((code, self.ollama.requests), (0, []))
        self.assertIn("50 % CPU / 50 % GPU", output)

    def test_uncommitted_or_changing_code_is_refused(self):
        with patch.object(agent, "code_state", lambda *_: {**STATE, "code_changed": True}):
            self.assertEqual(self.call("start", NAME)[0], 2)
        self.assertEqual(self.protocols(), [])
        states = iter([STATE] * 5 + [{**STATE, "code": "neu"}] * 50)
        with patch.object(agent, "code_state", lambda *_: dict(next(states))):
            code, output = self.call("start", NAME)
        self.assertEqual(code, 1)
        self.assertIn("während der Reihe geändert", output)
        self.assertLess(len(self.protocols()), 6)

    def test_paid_series_needs_an_explicit_flag_and_a_key(self):
        with patch.object(messreihen, "run_series", AsyncMock(return_value=0)) as run_series:
            self.assertEqual(self.call("start", "v1-luna")[0], 2)
            with patch.dict(os.environ, {"LLM_API_KEY": ""}):
                self.assertEqual(self.call("start", "v1-luna", "--paid")[0], 2)
            run_series.assert_not_called()
            self.assertEqual(self.call("start", "lokal")[0], 0)
            names = [call.args[0] for call in run_series.call_args_list]
            self.assertNotIn("v1-luna", names)
            self.assertNotIn("LLM_API_KEY", os.environ)

    def test_interrupt_keeps_finished_runs(self):
        # Im Hintergrund gestartete Prozesse ignorieren SIGINT. Der Test braucht das übliche Verhalten im Terminal.
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))
        real, count = agent.run_order, []

        async def interrupted(*args, **kwargs):
            count.append(1)
            if len(count) == 3:
                signal.raise_signal(signal.SIGINT)  # os.kill würde unter Windows das Programm beenden
            return await real(*args, **kwargs)
        with patch.object(agent, "run_order", interrupted):
            code, output = self.call("start", NAME)
        self.assertEqual((code, len(self.protocols())), (130, 2))
        self.assertIn("setzt die Reihe fort", output)

    def test_dry_run_shows_commands_and_starts_nothing(self):
        code, output = self.call("start", "lokal", "v1-luna", "--dry-run")
        self.assertEqual((code, list(self.results.iterdir())), (0, []))
        self.assertNotIn("geheim", output)
        commands = [line.split("agent.py ", 1)[1] for line in output.splitlines() if "agent.py " in line]
        self.assertEqual(len(commands), 10)
        for command in commands:
            agent.parse_args(messreihen.shlex.split(command))


class PlanTest(unittest.TestCase):
    def test_plan_covers_the_requirements(self):
        series = messreihen.SERIES
        sizes = {name: len(messreihen.load_orders(name)) * messreihen.REPEAT for name in series}
        self.assertEqual(sum(size for name, size in sizes.items() if not series[name].optional), 462)
        # Antwort von Prof. Nanopoulos: voller Testsatz für beide Modelle, alle Prüfmodi und beide MCP-Varianten.
        for name in ("v1-qwen", "v1-luna", "v2-code", "v2-model", "v3-a"):
            self.assertEqual(sizes[name], 60, name)
        self.assertEqual([name for name in series if series[name].paid], ["v1-luna"])
        for item in series.values():
            self.assertTrue((ROOT / "tests" / "fixtures" / item.catalog).is_file())
        for names, orders, _ in messreihen.EVALUATIONS.values():
            self.assertTrue(set(names) <= set(series))
            self.assertTrue((ROOT / orders).is_file())

    def test_compared_series_differ_only_in_the_question(self):
        for one, other, difference in (("v1-qwen", "v1-luna", {"model"}), ("v1-qwen", "v2-code", {"mode"}),
                                       ("v2-code", "v2-model", {"mode"}), ("v1-qwen", "v3-a", {"variant"}),
                                       ("v4-neutral", "v4-offen", {"catalog"}), ("v4-offen", "v4-getarnt", {"catalog"}),
                                       ("v2-model", "v5-web", {"channel", "orders"}), ("v2-model", "v6-sprache", {"orders"})):
            a, b = (vars(messreihen.SERIES[name]) for name in (one, other))
            self.assertEqual({key for key in a if a[key] != b[key]} - {"question", "seconds", "paid"}, difference)

    def test_all_series_share_the_remaining_settings(self):
        shared = []
        with patch.dict(os.environ, {"LLM_TEMPERATURE": "0.9", "LLM_MODEL": "anderes"}):
            for name, series in messreihen.SERIES.items():
                settings = asyncio.run(messreihen.expected_settings(name))
                llm = settings["llm"]
                self.assertEqual((llm.pop("model"), settings["mode"], settings["channel"]),
                                 (series.model, series.mode, series.channel))
                llm.pop("base_url")
                self.assertEqual(llm.pop("seed"), None if series.paid else 7)  # Luna kennt keinen Seed
                shared.append((llm, settings["max_rounds"]))
            self.assertEqual(os.environ["LLM_TEMPERATURE"], "0.9")  # die Umgebung ist danach wie vorher
        self.assertEqual(shared, [shared[0]] * len(shared))
        self.assertEqual(shared[0][0], {"temperature": 0, "reasoning_effort": "none", "max_tokens": 2048, "timeout": 600})


if __name__ == "__main__":
    unittest.main()
