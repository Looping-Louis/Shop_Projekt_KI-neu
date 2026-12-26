"""Tests für die Detailansicht (agent_trace.py). Ohne Sprachmodell, mit dem echten MCP-Server aus test_agent.py."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import agent
import agent_policy as rules
import agent_trace as trace
from agent_llm import Llm, LlmError, LlmSettings
from test_agent import AgentTestCase, FakeLlm, prefer, raw_policy

ROOT = Path(agent.__file__).resolve().parent
VARIANTS = json.loads((ROOT / "testsatz_formulierung.json").read_text(encoding="utf-8"))
ORDERS = {item["id"]: item for item in json.loads((ROOT / "testsatz.json").read_text(encoding="utf-8"))}


def condition(attribute, op, value, **weight) -> dict:
    return {"attribute": attribute, "op": op, "value": value, **weight}


def understood(order: str, mode: str = "code", **raw) -> dict:
    """Protokoll nach dem Verstehen, wie es die Ausgabe bekommt."""
    raw = raw_policy(**raw)
    return {"order": order, "policy_raw": raw, "policy": rules.read_policy(raw, order).to_dict(), "settings": {"mode": mode}}


class PassageTest(unittest.TestCase):
    def found(self, order, field, value, op="", kind="Pflicht"):
        """(Textstellen, Hinweise) zu einer einzelnen Vorgabe."""
        item = trace.Item(kind, field, value, "", op)
        places = trace.passages(item, order)
        return [clause for clause, _ in places], trace.remarks(item, places)

    def test_every_requirement_of_the_wordings_is_found_and_wrong_numbers_are_not(self):
        for variant in VARIANTS:
            for order in (variant["order"], ORDERS[variant["basis"]]["order"]):
                listed = trace.items(trace.model_policy(raw_policy(**variant["expected_policy"])))
                self.assertEqual(trace.unassigned(order, listed), [], order)
                for item in listed:
                    if item.kind == "Freitext":  # steht im Soll auf Deutsch, der Auftrag kann Englisch sein
                        continue
                    with self.subTest(order=order, field=item.field):
                        self.assertTrue(trace.passages(item, order))
                        if type(item.value) in (int, float):
                            self.assertEqual(self.found(order, item.field, item.value * 1.5 + 1)[0], [])

    def test_units_and_spellings(self):
        for order, field, value in (
            ("in 48 Stunden", "max_delivery_days", 2), ("bis übermorgen", "max_delivery_days", 2),
            ("within three working days", "max_delivery_days", 3), ("in einer Woche", "max_delivery_days", 5),
            ("mit 20 Ah", "capacity_mah", 20000), ("with 20,000 mAh", "capacity_mah", 20000),
            ("unter 0,4 kg", "weight_g", 400), ("für €11.89", "max_total_price_eur", 11.89),
            ("50 Cent je Werktag früher", "delivery_day_value_cents", 50), ("Händler ab 4,5 Sternen", "min_seller_rating", 4.5),
            ("Händlerbewertung mindestens 4,0", "min_seller_rating", 4), ("kabellos laden", "wireless_output_w", 1),
        ):
            with self.subTest(order=order):
                self.assertEqual(self.found(order, field, value)[0], [order])
        # Die Zahl allein genügt nicht: andere Einheit, Modellname oder Teil einer anderen Zahl.
        for order, field, value in (("PicoPort Mini 5", "capacity_mah", 5000), ("in 27 Tagen", "max_total_price_eur", 27),
                                    ("für 27 € in einem Werktag", "delivery_day_value_cents", 100),
                                    ("mit 20.000 mAh", "capacity_mah", 20), ("Travel 20 Pro", "product_name", "Travel 2")):
            with self.subTest(order=order):
                self.assertEqual(self.found(order, field, value), ([], []))

    def test_doubtful_passages_are_marked(self):
        similar, topic = "ähnliches, aber anderes Merkmal", "nur den Wert, nicht das Merkmal"
        both = "Mindestens 20 W über USB-C und mindestens 20 W kabellos."
        for order, field, op, value, count, note in (
            ("Keine schwarze Powerbank.", "color", "equal", "Schwarz", 1, "Verneinung"),
            ("Der Preis ist mir egal.", "preferences.total_price", "", None, 1, "Verneinung"),
            ("Nicht die Travel 20 Pro, sondern die Travel 20.", "product_name", "", "Travel 20 Pro", 1, "Verneinung"),
            ("Mit integriertem Kabel.", "integrated_usb_c_cable", "equal", False, 1, "keine Verneinung"),
            ("Höchstens 300 g.", "weight_g", "min", 300, 1, "Obergrenze"),
            ("Nicht weniger als 10.000 mAh.", "capacity_mah", "max", 10000, 1, "Untergrenze"),
            (both, "wireless_output_w", "min", 20, 2, "mehrere Textstellen"), (both, "wireless_output_w", "min", 20, 2, similar),
            ("15 W kabellos und 65 W über USB-C.", "wireless_output_w", "min", 65, 1, similar),
            ("Für jeden Werktag früher zahle ich 2 € mehr.", "max_total_price_eur", "max", 2, 1, similar),
            ("Ich brauche mindestens 20 Watt.", "max_single_usb_c_output_w", "min", 20, 1, topic),
        ):
            with self.subTest(order=order, note=note):
                places, notes = self.found(order, field, value, op)
                self.assertEqual(len(places), count)
                self.assertIn(note, " ".join(notes))
        # Diese Verneinungen gehören zur Grenze und stellen sie nicht infrage.
        for order in ("Mehr als 30 Euro will ich nicht ausgeben.", "Nicht mehr als 30 Euro.", "No more than €30."):
            with self.subTest(order=order):
                self.assertEqual(self.found(order, "max_total_price_eur", 30, "max")[1], [])

    def test_contradicting_or_missed_numbers_are_listed(self):
        text = "\n".join(trace.assignment_lines(understood(
            "Höchstens 30 €, notfalls gehen auch 35 €. Lieferung in 2 Tagen.", max_total_price_eur=30)))
        self.assertIn("Keiner Vorgabe zugeordnet: „35 €“ in „notfalls gehen auch 35 €“", text)
        self.assertIn("Keiner Vorgabe zugeordnet: „2 Tagen“", text)
        self.assertIn("beweisen kein richtiges Verständnis", text)


class OriginTest(unittest.TestCase):
    def origins(self, order, **raw) -> dict:
        run = understood(order, **raw)
        return {(item.field, item.weight): origin for item, origin in
                trace.assignments(run["policy_raw"], trace.restore_policy(run["policy"]))}

    def test_silent_corrections_become_visible(self):
        two = [*prefer("total_price"), *prefer("delivery_time", "niedrig")]
        price, speed = ("preferences.total_price", "hoch"), ("preferences.delivery_time", "niedrig")
        origins = self.origins("Für jeden Werktag früher zahle ich 2 € mehr.", max_total_price_eur=2,
                               delivery_day_value_cents=100, preferences=two)
        self.assertIn("vom Programm geändert, Modell: Vorliebe 1,00 €", origins["delivery_day_value_cents", ""])
        self.assertIn("verworfen", origins["max_total_price_eur", ""])
        self.assertIn("durch den Aufpreis ersetzt", origins[price])
        self.assertIn("durch den Aufpreis ersetzt", origins[speed])

        origins = self.origins("Bei gleichem Preis die schnellere Lieferung.", preferences=two)
        self.assertEqual(origins["priority_order", ""], "vom Programm aus dem Auftrag gelesen")
        self.assertIn("durch die Reihenfolge ersetzt", origins[speed])

        origins = self.origins("Eine schwarze Powerbank.", product_name="Powerbank",
                               wished_attributes=[condition("color", "equal", "Schwarz", weight="mittel")])
        self.assertIn("vom Programm geändert, Modell: Vorliebe Farbe Schwarz", origins["color", ""])
        self.assertIn("verworfen", origins["product_name", ""])
        self.assertEqual(origins[price], "vom Programm ergänzt")

        origins = self.origins("Mit 10.000 mAh.", required_attributes=[condition("capacity_mah", "min", "viel")])
        self.assertIn("verworfen", origins["capacity_mah", ""])

    def test_normal_output_names_added_preferences(self):
        self.assertIn("Gesamtpreis (hoch, vom Programm ergänzt)", "\n".join(agent.policy_lines(understood("Slim 10"))))
        run = understood("Der Preis zählt.", preferences=prefer("total_price"), uncheckable_requirements=["kostenloser Versand"])
        text = "\n".join(agent.policy_lines(run))
        self.assertNotIn("ergänzt", text)
        self.assertIn("Nicht durch das Programm prüfbar: kostenloser Versand", text)

    def test_model_mode_says_that_corrections_have_no_effect(self):
        note = "beeinflusst seine Wahl nicht"
        self.assertIn(note, "\n".join(trace.assignment_lines(understood("Slim 10", "model"))))
        self.assertNotIn(note, "\n".join(trace.assignment_lines(understood("Slim 10", "model+code"))))


class CalculationTest(AgentTestCase):
    async def test_calculation_is_exactly_the_one_that_decided(self):
        policies = {item["basis"]: item["expected_policy"] for item in VARIANTS}
        policies |= {
            "T01": {"preferences": prefer("total_price")},
            "T08": {"product_name": "PicoPort Mini 10", "min_seller_rating": 4.0},
            "T13": {"product_name": "Teralume Travel 20"}, "T15": {"product_name": "Teralume Duo 15"},
            "T16": {"product_name": "Teralume Duo 15"}, "T17": {"product_name": "Nuvora Magnet 5"},
            "T18": {"required_attributes": [condition("weight_g", "max", 300)],
                    "preferences": [*prefer("total_price"), *prefer("seller_rating", "mittel"), *prefer("weight_g", "niedrig")],
                    "wished_attributes": [condition("color", "equal", "Schwarz", weight="mittel")]}}
        for order_id, item in ORDERS.items():
            with self.subTest(order=order_id):
                run = await self.run_agent(FakeLlm(raw_policy(**policies.get(order_id, {}))), order=item["order"])
                run = json.loads(json.dumps(run))  # so, wie es aus der Datei kommt
                policy, ranking = trace.restore_policy(run["policy"]), run["evaluation"]["ranking"]
                self.assertEqual(json.loads(json.dumps(policy.to_dict())), run["policy"])
                texts = trace.calculation(ranking, policy)
                self.assertEqual(list(texts), [entry["offer_id"] for entry in ranking])
                offers = [trace._offer(entry) for entry in ranking]
                for entry in ranking:
                    parts = [(rules.WEIGHTS[weight], rules.preference_scores(offers, single)[entry["offer_id"]])
                             for weight, single in [*((w, rules.Policy(preferences=[(c, w)])) for c, w in policy.preferences),
                                                    *((w, rules.Policy(wishes=[(c, w)])) for c, w in policy.wishes)]]
                    if parts:
                        total = sum(weight * value for weight, value in parts) / sum(weight for weight, _ in parts)
                        self.assertAlmostEqual(total, entry["score"], delta=2e-6)  # beide Seiten sind auf 6 Stellen gerundet
                        self.assertIn(f"= {entry['score']:.2f}", texts[entry["offer_id"]])
                    if policy.has_fixed_tradeoff:
                        self.assertIn(f"= {rules.format_euro(entry['comparison_total_cents'])}", texts[entry["offer_id"]])

    async def test_changed_rules_or_values_never_give_a_second_result(self):
        run = await self.run_agent(FakeLlm(raw_policy(product_name="Nuvora Slim 10", preferences=prefer("total_price"))))
        policy, ranking = trace.restore_policy(run["policy"]), run["evaluation"]["ranking"]
        self.assertIsNotNone(trace.calculation(ranking, policy))
        self.assertIsNone(trace.calculation([{**ranking[0], "score": 0.99}, *ranking[1:]], policy))
        self.assertIsNone(trace.calculation(ranking[::-1], policy))
        self.assertIsNone(trace.calculation([{"offer_id": "X"}], policy))  # älteres Format
        with patch.dict(rules.CRITERIA, {"total_price": False}):  # die Regeln von morgen
            self.assertIn("Keine Aufschlüsselung", "\n".join(trace.decision_lines(run)))

    async def test_model_choice_and_objections_are_shown_without_inventing_a_ranking(self):
        policy = raw_policy(product_name="Nuvora Slim 10", max_total_price_eur=25, preferences=prefer("total_price"))
        wrong = {"result": "recommendation", "offer_id": "PB-006-A3", "total_price_eur": 26.9, "delivery_days_max": 1,
                 "explanation": "x"}
        fetch = [[("get_product_details", {"product_id": "PB-006"}), ("get_offers", {"product_id": "PB-006"})]]
        run = await self.run_agent(FakeLlm(policy, list(fetch), decisions=[wrong]), mode="model")
        text = "\n".join(trace.decision_lines(run))
        self.assertIn("1. Versuch: PB-006-A3", text)
        self.assertIn("Vom Programm beanstandet: ", text)
        self.assertIn("nur protokolliert, nicht angewendet", text)
        self.assertNotIn("RECHNUNG DES PROGRAMMS", text)


class DetailsTest(AgentTestCase):
    policy = raw_policy(product_name="Nuvora Slim 10", preferences=prefer("total_price"))

    async def test_details_change_neither_the_model_input_nor_the_protocol(self):
        runs, inputs = [], []
        for details in (False, True):
            llm = FakeLlm(self.policy, [[("get_offers", {"product_id": "PB-006"})]])
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                run = await self.run_agent(llm, order="Slim 10, möglichst günstig", on_event=lambda kind, data, details=details:
                                           agent.print_live(kind, data, details=details))
            self.assertEqual("ZUORDNUNG ZUM AUFTRAG" in output.getvalue(), details)
            runs.append({key: value for key, value in run.items() if key not in ("started_at", "seconds", "wall_seconds", "stages")})
            for call in runs[-1]["tool_calls"]:
                call.pop("seconds")
            inputs.append(json.dumps(llm.seen, default=vars))
        self.assertEqual(runs[0], runs[1])
        self.assertEqual(inputs[0], inputs[1])

    async def test_an_error_in_the_details_does_not_stop_the_run(self):
        with patch.object(trace, "assignment_lines", side_effect=KeyError("x")), contextlib.redirect_stdout(io.StringIO()) as output:
            run = await self.run_agent(FakeLlm(self.policy), on_event=lambda kind, data: agent.print_live(kind, data, details=True))
        self.assertEqual(run["result"]["status"], agent.RECOMMENDATION)
        self.assertIn("DETAILANSICHT NICHT MÖGLICH", output.getvalue())

    def test_all_recordings_can_be_examined_afterwards(self):
        for path in sorted((ROOT / "demo" / "aufzeichnungen").glob("*.json")):
            with self.subTest(file=path.name):
                texts = []
                for details in (False, True):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        agent.replay(path, "http://shop", details=details)
                    texts.append(output.getvalue())
                self.assertNotIn("ZUORDNUNG", texts[0])
                self.assertIn("ZUORDNUNG ZUM AUFTRAG", texts[1])
                self.assertNotIn("Keine Aufschlüsselung", texts[1])
                self.assertTrue(set(texts[0].splitlines()) <= set(texts[1].splitlines()))  # nur Ergänzungen

    async def test_unusable_answers_stay_in_the_protocol(self):
        for finish_reason, calls in (("stop", 2), ("length", 1)):
            llm = Llm(LlmSettings("http://127.0.0.1:9/v1", "x", 0, None, None, 2, max_tokens=50))
            response = SimpleNamespace(usage=None, choices=[SimpleNamespace(
                finish_reason=finish_reason, message=SimpleNamespace(content='{"product_name": "Slim', tool_calls=None))])
            with self.subTest(finish_reason=finish_reason), \
                    patch.object(llm._client.chat.completions, "create", AsyncMock(return_value=response)):
                run = await self.run_agent(llm)
                self.assertEqual([call["text"] for call in run["llm_calls"]], ['{"product_name": "Slim'] * calls)
                self.assertIn('{"product_name": "Slim', "\n".join(trace.decision_lines(run)))
            await llm.aclose()

    async def test_no_credentials_in_the_protocol(self):
        # Anbieterfehler nennen teils den Schlüssel: Ihr Wortlaut wird nicht als Antwort gespeichert.
        llm = Llm(LlmSettings("http://127.0.0.1:9/v1", "x", 0, None, None, 2))
        with patch.object(llm._client.chat.completions, "create", AsyncMock(side_effect=RuntimeError("sk-geheim-1234567"))), \
                contextlib.suppress(RuntimeError, LlmError):
            await llm.chat("verstehen", [])
        self.assertNotIn("sk-geheim", json.dumps(llm.calls))
        await llm.aclose()

        secrets = {"LLM_API_KEY": "sk-geheim-1234567", "MONGODB_URI": "mongodb+srv://nutzer:pass-wort-99@cluster.example/shop"}
        run = {"llm_calls": [{"text": f"Schlüssel {secrets['LLM_API_KEY']}, {secrets['MONGODB_URI']}, pass-wort-99"}], "model": "ollama"}
        with patch.dict(os.environ, secrets), tempfile.TemporaryDirectory() as folder:
            text = agent.save_run(run, folder=Path(folder)).read_text(encoding="utf-8")
        for secret in ("sk-geheim", "pass-wort-99", "nutzer"):
            self.assertNotIn(secret, text)
        self.assertEqual(json.loads(text)["model"], "ollama")
        with patch.dict(os.environ, {"LLM_API_KEY": "ollama", "MONGODB_URI": ""}):  # Platzhalter bleibt lesbar
            self.assertIn('"model": "ollama"', agent.protocol_text(run))


if __name__ == "__main__":
    unittest.main()
