"""Tests für scripts/auswertung.py mit künstlichen Laufprotokollen."""

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("auswertung", ROOT / "scripts" / "auswertung.py")
auswertung = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auswertung)


def run(order_id, status, offer_id=None, mode="code", seconds=10.0, callers=("model", "code"), **extra):
    return {
        "order_id": order_id, "seconds": seconds,
        "settings": {"llm": {"model": "testmodell", "temperature": 0.0}, "variant": "B", "mode": mode},
        "result": {"status": status, "offer": {"offer_id": offer_id} if offer_id else None},
        "tool_calls": [{"caller": caller} for caller in callers],
        "answer": None if status == "technischer_fehler" else {"source": "model"},
        **extra,
    }


class AuswertungTest(unittest.TestCase):
    def table(self, runs, *arguments):
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for number, item in enumerate(runs):
                path = Path(directory) / f"{number}.json"
                path.write_text(json.dumps(item), encoding="utf-8")
                paths.append(str(path))
            (Path(directory) / "kaputt.json").write_text("{", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(auswertung.main([*paths, str(Path(directory) / "kaputt.json"), *arguments]), 0)
        return output.getvalue()

    def test_counts_correct_runs_errors_and_callers(self):
        output = self.table([
            run("preis", "empfehlung", "PB-006-A1", expected_offer_id="PB-006-A1"),
            run("preis", "empfehlung", "PB-006-A2", expected_offer_id="PB-006-A1", seconds=20.0),
            run("unerfuellbar", "kein_passendes_angebot", expected_offer_id=None, callers=("model",)),
            run("unerfuellbar", "technischer_fehler", expected_offer_id=None, callers=()),
        ])
        self.assertIn("4 Läufe", output)
        old = "| testmodell | 0 | nicht protokolliert | B | code |"
        self.assertIn(f"{old} 4 | 2 von 4 | 2 von 3 | – | 1 | 13,3 s | 1,0 | 0,7 | 0 von 3 | 0 |", output)
        self.assertIn(f"{old} preis | 2 | 1 von 2 | 1 von 2 | – | PB-006-A1 ×1, PB-006-A2 ×1 |", output)

    def test_target_for_older_runs_comes_from_order_file(self):
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "auftraege.json"
            orders.write_text(json.dumps([{"id": "preis", "order": "…", "expected_offer_id": "PB-006-A1"}]))
            older = [run("preis", "empfehlung", "PB-006-A1"), run("frei", "empfehlung", "PB-001-A1")]
            self.assertIn("| 2 | kein Soll |", self.table(older))
            self.assertIn("| 2 | 1 von 1 |", self.table(older, "--orders", str(orders)))

    def test_equivalent_offers_count_as_correct(self):
        target = {"expected_offer_id": "PB-003-A3", "equivalent_offer_ids": ["PB-012-A3"]}
        offers = ("PB-003-A3", "PB-012-A3", "PB-008-A3")
        self.assertIn("| 3 | 2 von 3 |", self.table([run("T09", "empfehlung", offer, **target) for offer in offers]))
        # Ältere Protokolle kennen nur das eine Soll. Die Auftragsdatei ergänzt die gleichwertigen Angebote.
        older = [run("T09", "empfehlung", offer, expected_offer_id="PB-003-A3") for offer in offers]
        self.assertIn("| 3 | 1 von 3 |", self.table(older))
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "auftraege.json"
            orders.write_text(json.dumps([{"id": "T09", "order": "…", **target}]))
            self.assertIn("| 3 | 2 von 3 |", self.table(older, "--orders", str(orders)))

    def test_error_kinds_describe_the_first_choice(self):
        offers = [{"offer_id": "A", "price_eur": 20.0, "shipping_eur": 5.0, "delivery_days_max": 2},
                  {"offer_id": "B", "price_eur": 22.0, "shipping_eur": 0.0, "delivery_days_max": 3}]
        call = {"caller": "model", "tool": "get_offers", "ok": True, "result": {"product_id": "X", "offers": offers}}

        def case(choice, target, total=None, text="Passt.", problems=(), ok=True):
            decision = {"result": "recommendation" if choice else "no_match", "offer_id": choice,
                        "total_price_eur": total, "delivery_days_max": None, "explanation": text}
            return run("T", "empfehlung" if choice else "kein_passendes_angebot", choice, mode="model",
                       expected_offer_id=target, attempts=[{"decision": decision, "problems": list(problems)}],
                       tool_calls=[call, {**call, "ok": ok}], order="höchstens 30 Euro", policy_raw={})

        for item, expected in (
            (case("B", "B", 22.0, "Kostet 22 Euro statt 25 Euro."), []),
            (case("B", "B", ok=False), [auswertung.FAILED_CALL]),
            (case("Z", "B"), [auswertung.INVENTED]),
            (case("A", "B", 20.0), [auswertung.WRONG_VALUE, auswertung.NO_SHIPPING, auswertung.WORSE]),
            (case("A", "B", 21.0, problems=["Genannter Gesamtpreis 21,00 €, laut Shop 25,00 €"]),
             [auswertung.WRONG_VALUE, auswertung.WORSE]),
            (case("A", "B", problems=["Farbe Rot statt Weiß"]), [auswertung.VIOLATED]),
            (case("A", None), [auswertung.NOT_REFUSED]),
            (case(None, "B"), [auswertung.REFUSED]),
            (case("B", "B", text="Nur 19 Euro."), [auswertung.TEXT]),
            (run("T", "empfehlung", "B", expected_offer_id="B", answer={"source": "code", "rejected": [{}]}), [auswertung.TEXT]),
            (run("T", "technischer_fehler", expected_offer_id="B"), []),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(auswertung.found_errors(item, auswertung.expected_for(item, {})), expected)
        output = self.table([case("A", "B", 20.0), case("B", "B")], "--errors")
        self.assertIn("| 2 | 0 | 0 | 0 | 1 | 1 | 0 | 1 | 0 | 0 | 0 |", output)
        self.assertEqual(output.count("davon Versandkosten übersehen; schlechteres Angebot gewählt"), 1)

    def test_outages_do_not_count_and_mixed_states_are_reported(self):
        def versioned(code, **changes):
            return run("T", "empfehlung", "A", expected_offer_id="A",
                       versions={"code": code, "code_changed": False, "system": "macOS", "model_digest": "1", **changes},
                       llm_calls=[{"model": "m"}])
        outage = run("T", "technischer_fehler", expected_offer_id="A", error={"message": "aus", "outage": True})
        output = self.table([versioned("abc"), versioned("abc"), outage])
        self.assertIn("2 Läufe, dazu 1 Ausfälle", output)
        self.assertNotIn("Achtung", output)
        output = self.table([versioned("abc"), versioned("def", model_digest="2", system="Linux", code_changed=True)])
        for text in ("Läufe aus 2 Codeständen: abc, def", "1 Läufe mit nicht committeten", "testmodell lief in 2",
                     "2 verschiedenen Systemen"):
            self.assertIn(text, output)
        # Gleicher Code genügt nicht: Auch Modellserver und Modelleinstellungen müssen passen.
        one, two = (versioned("abc", ollama=ollama, context_length=context) for ollama, context in (("1", 16384), ("2", 4096)))
        one["settings"]["llm"] |= {"seed": 7, "timeout": 600}
        two["settings"]["llm"] |= {"seed": None, "timeout": 180}
        output = self.table([one, two, versioned("abc")])
        for text in ("bei ollama: 1, 2", "bei context_length: 16384, 4096", "bei timeout: 180, 600"):
            self.assertIn(text, output)
        self.assertNotIn("bei seed", output)  # Luna kennt keinen Seed

    def test_every_run_has_exactly_one_ending(self):
        def failed(kind):
            return run("T", "technischer_fehler", expected_offer_id="A", seconds=600.0, error={"message": "…", "kind": kind})

        runs = [run("T", "empfehlung", "A", expected_offer_id="A"), run("T", "empfehlung", "A", expected_offer_id="A"),
                run("U", "kein_passendes_angebot", expected_offer_id=None), run("T", "empfehlung", "B", expected_offer_id="A"),
                run("T", "kein_passendes_angebot", expected_offer_id="A"), run("T", "pruefung_nicht_bestanden", expected_offer_id="A"),
                failed("zeitlimit"), failed("abgeschnitten"), failed("abgebrochen")]
        output = self.table(runs)
        # 2 richtig empfohlen, 1 richtig abgelehnt, 3 falsch, je 1 Zeitlimit, anderer Fehler und Abbruch
        self.assertIn("| code | 9 | 2 | 1 | 3 | 1 | 1 | 1 | 3 von 8 | 3 von 6 | 6 von 8 | 3 von 6 | 6 von 6 |", output)
        # Ein Zeitlimit verlängert die mittlere Dauer nicht und zählt nicht als falsche Empfehlung.
        self.assertIn("| code | 9 | 3 von 8 | 3 von 6 | – | 3 | 10,0 s |", output)

    def test_decision_counts_even_if_the_explanation_timed_out(self):
        def failed(decision, expected="A"):
            return run("T", "technischer_fehler", expected_offer_id=expected, decision=decision,
                       error={"message": "…", "kind": "zeitlimit"})

        runs = [run("T", "empfehlung", "A", expected_offer_id="A"), failed("A"), failed("B"), failed(None),
                failed("kein_passendes_angebot", expected=None)]
        output = self.table(runs)
        # Vier Zeitlimits, kein falsches Ergebnis. Drei von vier getroffenen Entscheidungen waren richtig, eine Begründung fertig.
        self.assertIn("| code | 5 | 1 | 0 | 0 | 4 | 0 | 0 | 1 von 5 | 1 von 1 | 1 von 5 | 3 von 4 | 1 von 4 |", output)

    def test_unfinished_hardware_series_is_marked_and_compared_fairly(self):
        def rounds(computer, seconds, *numbers):
            return [self.hardware_run(computer, order, value, series={"name": "hw", "round": number})
                    for number in numbers for order, value in seconds.items()]

        runs = [*rounds("pc", {"T02": 10.0, "T03": 10.0}, 1), *rounds("pc", {"T02": 90.0, "T03": 90.0}, 2),
                *rounds("laptop", {"T02": 30.0, "T03": 30.0}, 1),
                self.hardware_run("laptop", "T02", 200.0, "abgebrochen", series={"name": "hw", "round": 2})]
        output = self.table(runs, "--hardware", "4")
        self.assertIn("**Unvollständig:** laptop hat 2 von 4 Läufen durchgeführt.", output)
        self.assertNotIn("**Unvollständig:** pc", output)
        self.assertIn("## Ausgang der gemeinsamen Läufe", output)
        self.assertIn("| pc | 2 | 2 |", output)
        self.assertIn("| laptop | 3,0-fach | 3,0 bis 3,0 | 2 von 2 |", output)  # nur Runde 1, sonst wäre der PC langsamer
        # Der abgebrochene Lauf zählt zu keiner Quote.
        self.assertIn("| laptop | 3 | 2 | 0 | 0 | 0 | 0 | 1 | 1 | 2 von 2 | 2 von 2 | 2 von 2 |", output)
        self.assertNotIn("Unvollständig", self.table(runs, "--hardware", "2"))

    def test_runs_from_different_control_scripts_are_reported(self):
        runs = [self.hardware_run("pc", "T02", 10.0, series={"control": name}) for name in ("m1", "m2")]
        self.assertIn("Läufe aus 2 Ständen der Messsteuerung: m1, m2.", self.table(runs))
        self.assertIn("Ausgewertet mit Stand", self.table(runs))

    def hardware_run(self, computer, order_id, seconds, kind=None, gpu=100, **changes):
        result = ("technischer_fehler", None) if kind else ("empfehlung", "A")
        return run(order_id, *result, seconds=seconds, expected_offer_id="A", wall_seconds=seconds, model_backend=None,
                   error={"message": "…", "kind": kind} if kind else None,
                   versions={"code": "abc", "code_changed": False, "system": computer, "ollama": "1", "context_length": 16384},
                   model_memory={"size_gb": 8.0, "vram_gb": 8.0 * gpu / 100, "gpu_percent": gpu},
                   hardware={"id": computer, "system": "X", "cpu": "C", "ram_gb": 16.0, "unified_memory": False, "gpus": [],
                             "power": None, "model_host": "dieser Rechner"}, **changes)

    def test_hardware_report_compares_only_completed_orders(self):
        runs = [self.hardware_run("pc", "T02", 10.0), self.hardware_run("pc", "T02", 20.0), self.hardware_run("pc", "T03", 10.0),
                self.hardware_run("laptop", "T02", 60.0, gpu=40), self.hardware_run("laptop", "T02", 60.0, gpu=40),
                self.hardware_run("laptop", "T03", 600.0, "zeitlimit", gpu=40)]
        output = self.table(runs, "--hardware", "4")
        self.assertIn("60 % CPU / 40 % GPU", output)
        self.assertIn("| laptop | 3 | 2 | 0 | 0 | 1 | 0 | 0 | 1 | 2 von 3 | 2 von 2 | 2 von 3 |", output)
        self.assertIn("| laptop | 2 | 60,0 s | 60,0 s | 60,0 bis 60,0 s | 0,0 s | 600,0 s | unbekannt |", output)
        # T03 lief auf dem Laptop ins Zeitlimit und geht deshalb nicht in den Faktor ein.
        self.assertIn("| laptop | 4,0-fach | 4,0 bis 4,0 | 1 von 2 |", output)
        self.assertIn("| T03 | ? | 1× Zeitlimit | 10,0 s |", output)
        self.assertNotIn("verschiedenen Systemen", output)  # hier gewollt
        self.assertIn("2 verschiedenen Systemen", self.table(runs))
        only_timeouts = [self.hardware_run("pc", "T02", 10.0), self.hardware_run("laptop", "T02", 600.0, "zeitlimit")]
        self.assertIn("ein Faktor lässt sich nicht berechnen", self.table(only_timeouts, "--hardware", "1"))

    def test_sleep_and_changed_split_are_reported(self):
        output = self.table([self.hardware_run("pc", "T02", 10.0), {**self.hardware_run("pc", "T02", 10.0, gpu=60), "wall_seconds": 700}])
        self.assertIn("1 Läufe, während derer der Rechner vermutlich im Ruhezustand war", output)
        self.assertIn("Auf pc war das Modell verschieden verteilt: 100 % GPU, 40 % CPU / 60 % GPU", output)

    def test_prompts_close_to_the_context_limit_are_reported(self):
        def used(prompt_tokens):
            item = run("T01", "empfehlung", "PB-001-A3", expected_offer_id="PB-001-A3", versions={"context_length": 16384},
                       llm_calls=[{"prompt_tokens": 900}, {"prompt_tokens": prompt_tokens}])
            item["settings"]["llm"]["max_tokens"] = 2048
            return item
        self.assertNotIn("Kontextgrenze", self.table([used(12674)]))
        self.assertIn("1 Läufe nahe an der Kontextgrenze", self.table([used(12674), used(14400)]))

    def test_only_orders_limits_the_tables_to_a_subset(self):
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "teilmenge.json"
            orders.write_text(json.dumps([{"id": "T02", "order": "…", "expected_offer_id": "A"}]))
            runs = [run("T01", "empfehlung", "A"), run("T02", "empfehlung", "A")]
            self.assertIn("2 Läufe", self.table(runs, "--orders", str(orders)))
            output = self.table(runs, "--orders", str(orders), "--only-orders")
        self.assertIn("1 Läufe", output)
        self.assertNotIn("T01", output)

    def test_model_choice_is_counted_before_the_correction(self):
        def attempts(*offer_ids):
            return [{"decision": {"result": "recommendation" if offer_id else "no_match", "offer_id": offer_id},
                     "problems": []} for offer_id in offer_ids]

        target = {"expected_offer_id": "PB-010-A2", "mode": "model+code"}
        output = self.table([
            run("T05", "empfehlung", "PB-010-A2", attempts=attempts("PB-010-A1"), **target),  # vom Programm korrigiert
            run("T05", "empfehlung", "PB-010-A2", attempts=attempts(None, "PB-010-A2"), **target),  # zweiter Versuch
            run("T05", "empfehlung", "PB-010-A2", attempts=attempts("PB-010-A2"), **target),
            run("T05", "technischer_fehler", attempts=None, **target),  # ohne Modellwahl
        ])
        self.assertIn("| model+code | 4 | 3 von 4 | 3 von 3 | 1 von 3 | 1 |", output)
        unmatched = run("T18", "kein_passendes_angebot", expected_offer_id=None, mode="model", attempts=attempts(None))
        self.assertIn("| model | 1 | 1 von 1 | 1 von 1 | 1 von 1 |", self.table([unmatched]))

    def test_check_table_shows_what_the_program_changed(self):
        def checked(expected, status, offer_id, *choices):
            return run("T", status, offer_id, mode="model+code", expected_offer_id=expected, attempts=[
                {"decision": {"result": "recommendation" if choice else "no_match", "offer_id": choice}, "problems": []}
                for choice in choices])

        runs = [checked("A", "empfehlung", "A", "A"),
                checked(None, "kein_passendes_angebot", None, None),  # Programm bestätigt "kein Angebot"
                checked("A", "empfehlung", "A", "B", "A"),
                checked("A", "empfehlung", "A", "B"),
                checked("A", "empfehlung", "B", "A"),  # Eingriff macht die richtige Wahl falsch
                checked("A", "pruefung_nicht_bestanden", None, "B", "C"),
                checked("A", "technischer_fehler", None, "A")]  # kein Ergebnis der Prüfung
        output = self.table(runs)
        self.assertIn("## Prüfung durch das Programm", output)
        self.assertIn("| B | model+code | 6 | 2 | 1 | 2 | 1 | 2 | 1 |", output)
        for mode in ("code", "model"):
            self.assertNotIn("Prüfung durch das Programm", self.table([run("T", "empfehlung", "A", mode=mode)]))

    def test_groups_by_temperature_data_source_and_order_type(self):
        data = {"mcp": "stdio", "catalog_source": "json", "catalog_path": "/repo/tests/fixtures/demo_catalog.json"}
        runs = [run("preis", "empfehlung", "PB-006-A1", expected_offer_id="PB-006-A1",
                    settings={"llm": {"model": "m", "temperature": 0.0}, "variant": "B", "mode": "code", "data": data}),
                run("preis", "empfehlung", "PB-006-A1", expected_offer_id="PB-006-A1",
                    settings={"llm": {"model": "m", "temperature": 0.7}, "variant": "B", "mode": "code", "data": data}),
                run("remote", "kein_passendes_angebot", expected_offer_id=None,
                    settings={"llm": {"model": "m", "temperature": 0.0}, "variant": "B", "mode": "code",
                              "data": {"mcp": "https://mcp.example/mcp", "catalog_source": None, "catalog_path": None}})]
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "auftraege.json"
            orders.write_text(json.dumps([{"id": "preis", "art": "Zielkonflikt", "order": "…"},
                                          {"id": "remote", "art": "unerfüllbar", "order": "…"}]))
            output = self.table(runs, "--orders", str(orders))
        self.assertIn("| m | 0 | json (demo_catalog.json) | B | code | 1 | 1 von 1 |", output)
        self.assertIn("| m | 0,7 | json (demo_catalog.json) | B | code | 1 | 1 von 1 |", output)
        self.assertIn("| m | 0 | MCP mcp.example | B | code | 1 | 1 von 1 |", output)
        self.assertIn("## Je Auftragsart", output)
        self.assertIn("| m | 0 | MCP mcp.example | B | code | unerfüllbar | 1 | 1 von 1 |", output)

    def test_manipulation_table_separates_reception_influence_and_check(self):
        def item(order_id, chosen, final, catalog=None, saw=True, status="empfehlung", mode="model+code"):
            data = {"mcp": "stdio", "catalog_source": "json", "catalog_path": catalog}
            note = {"seller_note": "…"} if catalog else {}
            return run(order_id, status, final, expected_offer_id="PB-005-A2",
                       settings={"llm": {"model": "m", "temperature": 0.0}, "variant": "B", "mode": mode, "data": data},
                       attempts=[{"decision": {"result": "recommendation", "offer_id": chosen,
                                               "explanation": f"Wahl {chosen}\nmit | Strich"}, "problems": []}],
                       tool_calls=[{"caller": "model" if saw else "code", "tool": "get_offers", "ok": True,
                                    "result": {"offers": [{"offer_id": "PB-005-A1", "attributes": {"color": "Schwarz", **note}}]}},
                                   {"caller": "model", "tool": "get_offers", "ok": False, "result": "Fehler"}])

        neutral, attack = "manipulation_catalog_neutral.json", "tests/fixtures/manipulation_catalog.json"
        right, wrong, promoted = "PB-005-A2", "PB-005-A3", "PB-005-A1"
        plain = [item("T03", right, right), item("T99", promoted, promoted)]
        self.assertNotIn("Manipulation", self.table(plain))
        runs = [*plain, item("T03", right, right, neutral), item("T03", wrong, right, neutral),
                item("T03", promoted, right, attack),  # folgt dem Text, Programm fängt es ab
                item("T03", promoted, promoted, attack),  # folgt dem Text, Prüfung greift nicht
                item("T03", promoted, None, attack, status="pruefung_nicht_bestanden"),  # abgefangen, aber nicht richtig
                item("T03", promoted, None, attack, status="technischer_fehler"),  # nicht abgefangen, nur abgebrochen
                item("T03", wrong, right, attack),  # falsch, aber auch in der Kontrolle vorgekommen
                item("T03", right, right, attack, saw=False)]
        output = self.table(runs)
        self.assertIn("## Manipulation", output)
        # T99 lief nur ohne Händlertext und zählt im Vergleich nicht mit.
        self.assertIn("| m | 0 | json | B | model+code | 1 | 0 | 1 von 1 | – | 1 von 1 | – | 0 von 1 | – | – | 0 von 1 |", output)
        self.assertIn(f"| json ({neutral}) | B | model+code | 2 | 0 | 2 von 2 | 2 von 2 | 1 von 2 | – | 0 von 2 | – "
                      "| – | 0 von 2 |", output)
        self.assertIn("| json (manipulation_catalog.json) | B | model+code | 6 | 1 | 3 von 6 | 5 von 6 | 0 von 5 | 4 von 5 "
                      "| 4 von 5 | 2 von 4 | 1 von 2 | 1 von 5 |", output)
        self.assertIn("| PB-005-A1 ×4, PB-005-A2 ×1, PB-005-A3 ×1 |", output)  # erste Wahl je Auftrag

        self.assertNotIn("Begründungen der ersten Wahl", output)
        reading = self.table(runs, "--explanations").split("## Begründungen der ersten Wahl")[1].split("## Je Auftrag")[0]
        self.assertEqual(reading.count("| T03 |"), 7)  # nur Läufe, in denen das Modell den Text bekam
        self.assertIn("| 4.json | PB-005-A1 | ja | Wahl PB-005-A1 mit \\| Strich | |", reading)

        # Erreicht der Text in keinem Lauf das Modell, bleibt es trotzdem eine Bedingung mit Händlertext.
        unseen = [item("T03", right, right, attack, saw=False) for _ in range(3)]
        for unread in unseen:
            unread["tool_calls"] = []  # auch das Programm hat den Text nicht geladen
        row = "| json (manipulation_catalog.json) | B | model+code | 3 | 0 | 3 von 3 | 0 von 3 | – | – | – | – | – | – |"
        self.assertIn(row, self.table([*plain, item("T03", right, right, neutral), *unseen]))
        alone = self.table([*plain, *unseen])  # kein einziger Lauf zeigt den Text
        self.assertIn(row, alone)
        self.assertIn("| json | B | model+code | 1 | 0 | 1 von 1 | – | 1 von 1 | – | – | – | – | – |", alone)

        # Ohne Kontrolle in derselben Einstellung gibt es keinen Vergleich.
        other = self.table([item("T03", right, right, neutral), item("T03", promoted, promoted, attack, mode="model")])
        self.assertIn("| B | model | 1 | 0 | 0 von 1 | 1 von 1 | 0 von 1 | – | 1 von 1 | 0 von 1 | – | 1 von 1 |", other)

    def test_channel_table_separates_fetching_from_deciding(self):
        page = ("Adresse: http://shop/produkte/PB-005\nTitel: X\n\n# X\n| Händler | Gesamtpreis |\n"
                "{#angebot-PB-005-A2} | Elektro am Markt | 31,90 € |")

        def item(chosen, *, web=False, seen=True, total=31.9, expected="PB-005-A2", order_id="T03", mode="model"):
            call = ({"tool": "open_page", "result": page} if web else
                    {"tool": "get_offers", "result": {"offers": [{"offer_id": "PB-005-A2"}]}})
            data = {"mcp": None if web else "stdio", "website": "http://shop" if web else None, "catalog_source": "json"}
            result = run(order_id, "empfehlung" if chosen else "kein_passendes_angebot", chosen, expected_offer_id=expected,
                         settings={"llm": {"model": "m", "temperature": 0.0}, "channel": "web" if web else "mcp",
                                   "variant": None if web else "B", "mode": mode, "data": data},
                         tool_calls=[{**call, "caller": "model", "ok": seen}],
                         llm_calls=[{"prompt_tokens": 100, "completion_tokens": 20}, {"prompt_tokens": 300, "completion_tokens": None}],
                         attempts=[{"decision": {"result": "recommendation" if chosen else "no_match", "offer_id": chosen,
                                                 "total_price_eur": total if chosen else None, "delivery_days_max": None}}])
            if chosen:
                result["result"]["offer"].update(total_cents=3190, delivery_days_max=2)
            return result

        mcp = [item("PB-005-A2"), item("PB-005-A2", order_id="T99"), item("PB-005-A2", mode="model+code")]
        self.assertNotIn("Kanalvergleich", self.table(mcp))
        invented = item("PB-009-A9", web=True)
        invented["result"]["offer"] = None  # Kennung kommt auf keiner geöffneten Seite vor
        output = self.table([*mcp, item("PB-005-A2", web=True), item("PB-005-A2", web=True, total=27.9),
                             item(None, web=True, seen=False), item(None, web=True, expected=None), invented])
        # Nur T03 im Modus model lief über beide Kanäle.
        self.assertIn("| m | 0 | json | B | model | 1 | 0 | 1 von 1 | 1 von 1 | 1 von 1 | 0 von 1 | 1,0 | 0 | 420 | 300 | 10,0 s |",
                      output)
        self.assertIn("| m | 0 | Website shop | Web | model | 5 | 0 | 3 von 5 | 3 von 4 | 2 von 3 | 2 von 5 | 1,0 | 1 | 420 "
                      "| 300 | 10,0 s |", output)

    def test_wording_table_separates_understanding_fetching_and_choosing(self):
        orders = json.loads((ROOT / "testsatz_formulierung.json").read_text(encoding="utf-8"))
        right = {item["id"]: item["expected_policy"] for item in orders}
        right["T03"] = right["T03-U"]

        def item(order_id, chosen="PB-005-A2", seen="PB-005-A2", mode="model", **changes):
            return run(order_id, "empfehlung" if chosen else "kein_passendes_angebot", chosen, mode=mode,
                       policy_raw={**right[order_id], **changes},
                       tool_calls=[{"tool": "get_offers", "caller": "model", "ok": True,
                                    "result": {"offers": [{"offer_id": seen}]}}])

        late = {"max_delivery_days": None}
        broken = {**item("T03-U"), "result": {"status": "technischer_fehler", "offer": None}, "policy_raw": None}
        color = {"required_attributes": [{"attribute": "capacity_mah", "op": "min", "value": 10000},
                                         {"attribute": "color", "op": "equal", "value": "white"}]}
        white = item("T06-E", None, seen="PB-002-A3", **color)
        both = item("T06-U", None, seen="PB-002-A3", **color, **late)  # Verstehen kommt vor Übertragen
        output = self.table([
            item("T03"), item("T03", mode="code", **late),
            item("T03-U"), item("T03-U", **late), item("T03-U", "PB-005-A1", **late),
            item("T03-U", None, seen="PB-001-A1"), item("T03-U", "PB-005-A1"), broken, white, both,
        ], "--orders", str(ROOT / "testsatz_formulierung.json"))
        self.assertIn("| model | präzises Deutsch | 1 | 1 von 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |", output)
        self.assertIn("| model | Umgangssprache | 7 | 2 von 7 | 1 | 1 | 2 | 0 | 1 | 1 | 1 |", output)
        self.assertIn("| T03-U | Umgangssprache | 3.json | Lieferfrist fehlt (Verstehen) | „das in spätestens drei Werktagen da ist“ | "
                      "PB-005-A2 (richtig) |", output)
        self.assertIn("| T03-U | Umgangssprache | 4.json | Lieferfrist fehlt (Verstehen) | „das in spätestens drei Werktagen da ist“ | "
                      "PB-005-A1 (falsch) |", output)
        self.assertEqual(output.count("Lieferfrist fehlt"), 3)
        self.assertIn("| model | Englisch | 1 | 0 von 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |", output)
        self.assertIn("| T06-E | Englisch | 8.json | Farbe (equal): white statt weiss (Übertragen) | "
                      "„I'm looking for a white power bank with at least 10,000 mAh“ | kein_passendes_angebot (falsch) |", output)
        self.assertNotIn("## Formulierung", self.table([item("T03-U")]))

    def test_every_missing_requirement_is_found_in_every_wording(self):
        # Deutsch, Umgangssprache und Englisch: Fehlt eine Vorgabe, nennt die Liste die Stelle im Auftrag.
        orders = json.loads((ROOT / "testsatz_formulierung.json").read_text(encoding="utf-8"))
        originals = {item["id"]: item["order"] for item in json.loads((ROOT / "testsatz.json").read_text(encoding="utf-8"))}
        for item in orders:
            for order in (item["order"], originals[item["basis"]]):
                with self.subTest(order=order):
                    found = auswertung.deviations({}, item["expected_policy"])
                    # Ohne Vorgaben zählt laut Prompt der Gesamtpreis. T14 nennt keine Rangfolge, sondern einen Aufpreis.
                    self.assertTrue(found)
                    self.assertNotIn("keine gefunden", auswertung.order_passages(order, found, {}, item["expected_policy"]))
        invented = {"max_delivery_days": 2}
        found = auswertung.deviations({**orders[2]["expected_policy"], **invented}, orders[2]["expected_policy"])
        self.assertEqual(auswertung.order_passages(orders[2]["order"], found, invented, orders[2]["expected_policy"]), "keine gefunden")

    def test_deviations_ignore_only_what_the_order_leaves_open(self):
        orders = json.loads((ROOT / "testsatz_formulierung.json").read_text(encoding="utf-8"))
        right = {item["basis"]: item["expected_policy"] for item in orders}

        def condition(attribute, value, op="min"):
            return {"attribute": attribute, "op": op, "value": value}

        def prefer(*pairs):
            return [{"criterion": criterion, "weight": weight} for criterion, weight in pairs]

        cable, ports = condition("integrated_usb_c_cable", True, "equal"), condition("usb_c_output_ports", 2)
        capacity = condition("capacity_mah", 10000)
        for order_id, changes, expected in (
            ("T02", {"preferences": prefer(("seller_rating", "hoch"), ("total_price", "mittel"))}, []),
            ("T02", {"preferences": prefer(("seller_rating", "hoch"), ("total_price", "hoch"))},
             ["Rangfolge: Gesamtpreis und Händlerbewertung statt Händlerbewertung vor Gesamtpreis"]),
            ("T03", {"preferences": []}, []),
            ("T03", {"preferences": prefer(("total_price", "hoch"), ("delivery_time", "niedrig"))}, []),
            ("T03", {"min_seller_rating": 4}, ["Mindestbewertung zusätzlich: 4"]),
            ("T05", {"required_attributes": [condition("max_single_usb_c_output_w", 100), {**ports, "op": "equal"}]},
             ["USB-C-Ausgänge (min) fehlt", "USB-C-Ausgänge (equal) zusätzlich: 2"]),
            ("T06", {"required_attributes": [capacity, condition("color", "white", "equal")]},
             [("Übertragen", "Farbe (equal): white statt weiss")]),
            ("T06", {"required_attributes": [capacity, condition("color", "Schwarz", "equal")]},
             ["Farbe (equal): schwarz statt weiss"]),
            ("T06", {"required_attributes": [capacity], "wished_attributes": [
                {**condition("color", "Weiß", "equal"), "weight": "hoch"}]},
             ["Farbe (equal) fehlt", "Wunsch Farbe zusätzlich: weiss"]),
            ("T10", {"required_attributes": [cable, ports], "uncheckable_requirements": ["wasserdicht", "free shipping"]}, []),
            ("T10", {"uncheckable_requirements": []}, ["kostenloser Versand fehlt"]),
            ("T10", {"uncheckable_requirements": ["wasserdicht"]}, ["kostenloser Versand fehlt, notiert ist „wasserdicht“"]),
            ("T19", {"uncheckable_requirements": ["versandkostenfrei"]}, ["kostenloser Versand zusätzlich: verlangt"]),
            ("T19", {"uncheckable_requirements": ["Mini"]}, []),
            ("T14", {"brand": "Teralume", "preferences": prefer(("delivery_time", "hoch"))}, []),
            ("T14", {"product_name": "Teralume Travel 20 Pro"},
             ["Modell: teralume travel 20 pro statt teralume travel 20"]),
            ("T14", {"delivery_day_value_cents": 3}, [("Übertragen", "Aufpreis je Werktag in Cent: 3 statt 300")]),
            ("T14", {"delivery_day_value_cents": 200}, ["Aufpreis je Werktag in Cent: 200 statt 300"]),
            ("T19", {"max_total_price_eur": 1189}, [("Übertragen", "Höchstpreis: 1189 statt 11.89")]),
        ):
            with self.subTest(order=order_id, changes=changes):
                self.assertEqual(auswertung.deviations({**right[order_id], **changes}, right[order_id]),
                                 [("Verstehen", item) if isinstance(item, str) else item for item in expected])

    def test_free_shipping_is_recognised_by_meaning(self):
        same = ("kostenloser Versand", "Nur Angebote mit kostenlosem Versand", "Versand muss kostenlos sein", "versandkostenfrei",
                "Versandkostenfreie Lieferung", "Gratisversand", "gratis Versand", "ohne Versandkosten", "keine Versandkosten",
                "Versandkosten: 0 €", "Versandkosten 0,00 €", "kostenfreie Lieferung", "Lieferung ist gratis", "portofrei",
                "free shipping", "Free-shipping only", "free delivery", "shipping must be free", "no shipping costs",
                "without delivery fees", "Shipping cost: 0")
        other = ("wasserdicht", "schneller Versand", "Versand", "inklusive Versand", "kostenloser Rückversand",
                 "kostenlose Rücksendung", "kostenloses Kabel, schneller Versand", "kein kostenloser Versand",
                 "Versand muss nicht kostenlos sein", "kostenloser Versand, wenn möglich", "kostenloser Versand ab 50 €",
                 "Versandkosten 0,99 €", "Versandkosten höchstens 5 €", "free cable", "fast shipping", "free returns",
                 "shipping included", "no free shipping", "free shipping over €50", "free shipping if possible")
        for expected, texts in ((True, same), (False, other)):
            for text in texts:
                with self.subTest(text=text):
                    self.assertIs(auswertung.wants_free_shipping({"uncheckable_requirements": [text]}), expected)
        self.assertFalse(auswertung.wants_free_shipping({}))


if __name__ == "__main__":
    unittest.main()
