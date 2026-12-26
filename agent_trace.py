"""Detailansicht zu einem Lauf: agent.py --details, live und mit --replay.

Alles hier entsteht aus dem Laufprotokoll. Es gibt keine weitere Modellanfrage, und der Agent verwendet nichts davon.
- Zuordnung: Zu jeder Vorgabe sucht das Programm Stellen im Auftrag, an denen dieselbe Angabe steht. Das zeigt, wo eine
  Angabe steht, nicht warum das Modell sie so eingeordnet hat. Ob sie richtig verstanden wurde, muss man lesen.
- Herkunft: Vergleich der Vorgaben des Modells (policy_raw) mit denen nach der Prüfung durch das Programm (policy).
- Rechnung: dieselben Funktionen aus agent_policy.py, mit denen das Programm geordnet hat. Kommt heute etwas anderes
  heraus als im Protokoll steht, erscheint statt der Rechnung ein Hinweis.
"""

import json
import math
import re
from dataclasses import dataclass

import agent_policy as rules

# ---------------------------------------------------------------------------
# Textstellen im Auftrag
# ---------------------------------------------------------------------------

NUMBER_WORDS = {**{word: value for word, value in rules.NUMBER_WORDS.items() if not word.endswith("morgen")},
                "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
NUMBER = rf"\d+(?:[.,]\d+)*|(?:{'|'.join(NUMBER_WORDS)})(?=[\s-])"
# Einheit im Text -> (Größe, Umrechnung der Zahl in die Einheit der Vorgabe)
UNITS = (
    (r"€|euros?|eur", "Geld", lambda n: {n}),
    (r"cents?", "Geld", lambda n: {n / 100}),
    (r"(?:werk|arbeits)?tag(?:e[ns]?|s)?|(?:(?:working|business)\s+)?days?", "Tage", lambda n: {n}),
    (r"stunden?|hours?", "Tage", lambda n: {math.ceil(n / 24)}),
    (r"wochen?|weeks?", "Tage", lambda n: {n * 5, n * 7}),
    (r"mah", "Kapazität", lambda n: {n}),
    (r"ah", "Kapazität", lambda n: {n * 1000}),
    (r"w|watt", "Leistung", lambda n: {n}),
    (r"g|gramm|grams?", "Gewicht", lambda n: {n}),
    (r"kg|kilo(?:gramm)?", "Gewicht", lambda n: {n * 1000}),
    (r"(?:von|out\s+of)\s+5(?:\s+(?:punkt|stern|star|point)\w*)?|punkte?n?|sterne?n?|stars?", "Bewertung", lambda n: {n}),
)
MEASURE = re.compile(rf"(?<![\w.,])(?:€\s*(?P<euro>{NUMBER})|(?P<number>{NUMBER})[\s-]*(?:"
                     + "|".join(f"(?P<u{i}>{unit})" for i, (unit, _, _) in enumerate(UNITS)) + r"))(?!\w)", re.I)
DAY_WORDS = {"übermorgen": 2, "morgen": 1, "tomorrow": 1}
QUANTITY = {"max_total_price_eur": "Geld", "delivery_day_value_cents": "Geld", "max_delivery_days": "Tage",
            "min_seller_rating": "Bewertung", "capacity_mah": "Kapazität", "weight_g": "Gewicht",
            "max_single_usb_c_output_w": "Leistung", "wireless_output_w": "Leistung"}

# Woran man im Text erkennt, um welches Merkmal es geht.
TOPIC = {field: re.compile(pattern, re.I) for field, pattern in {
    "total_price": r"günstig|billig|preis|cheap|price", "delivery_time": r"schnell|früh|lieferzeit|fast|earl|soon",
    "seller_rating": r"bewert|sterne?\b|rated|rating", "min_seller_rating": r"bewert|punkt|stern|rated|rating|star",
    "weight_g": r"leicht|gewicht|wieg|light|weigh|\d\s*k?g\b|gramm", "capacity_mah": r"kapazität|capacity|\d\s*m?ah\b",
    "max_single_usb_c_output_w": r"usb-?c", "wireless_output_w": r"kabellos|drahtlos|induktiv|wireless",
    "usb_c_output_ports": r"usb-?c", "usb_a_output_ports": r"usb-?a",
    "delivery_day_value_cents": r"früher|schneller|eingespart|earlier|sooner|faster",
    "integrated_usb_c_cable": r"(?:integriert|eingebaut|verbaut|built-in|integrated)\w*\s+(?:usb-?c[\s-]*)?(?:kabel|cable)",
    "extra_usb_c_cable_included": r"(?:abnehmbar|zusätzlich|lose|beilieg|extra|separate)\w*\s+(?:usb-?c[\s-]*)?(?:kabel|cable)",
}.items()}
# Verwechslungen: Das Merkmal steht nicht da, dafür eines mit derselben Einheit.
SIMILAR = {"max_single_usb_c_output_w": TOPIC["wireless_output_w"], "wireless_output_w": TOPIC["max_single_usb_c_output_w"],
           "max_total_price_eur": re.compile(r"früher|schneller|aufpreis|mehr\s+(?:wert|zu\s+zahlen)|drauf|earlier|sooner", re.I)}
ENGLISH_COLORS = {"white": "Weiß", "black": "Schwarz", "blue": "Blau", "grey": "Grau", "gray": "Grau", "silver": "Silber",
                  "red": "Rot", "green": "Grün", "yellow": "Gelb", "purple": "Lila", "brown": "Braun"}

SENTENCES = re.compile(r"(?<=[.!?;])\s+|\n+")
CLAUSES = re.compile(r"(?<=[:,])\s+|\s+(?:und|aber|sowie|and|but|plus)\s+|\s+bei\s+(?=höchstens|maximal|mindestens|gleich)"
                     r"|\s+(?=at\s+no\s+more\b)", re.I)
# Umschreibungen einer Grenze. Ihr "nicht" verneint nicht die Vorgabe.
UPPER_PHRASE = re.compile(r"\b(?:nicht|kein\w*|no|not)\s+(?:mehr|länger|später|schwerer|teurer|über|more|longer|later)\b"
                          r"|\b(?:mehr|länger|später|schwerer|teurer)\s+als\b.*\b(?:nicht|kein\w*)\b", re.I)
LOWER_PHRASE = re.compile(r"\b(?:nicht|no|not)\s+(?:weniger|unter|schlechter|less|lower)\b"
                          r"|\b(?:weniger|schlechter)\s+als\b.*\b(?:nicht|kein\w*)\b", re.I)
UPPER = re.compile(r"\b(?:höchstens|maximal|max|bis|unter|spätestens|innerhalb|at most|up to|under|within)\b", re.I)
LOWER = re.compile(r"\b(?:mindestens|wenigstens|min|ab|über|at least|minimum)\b", re.I)
NEGATION = re.compile(r"\b(?:nicht|kein\w*|ohne|egal|unwichtig|not|no|without|don't|doesn't)\b", re.I)


@dataclass(frozen=True)
class Item:
    """Eine Vorgabe, wie sie in policy_raw oder policy steht."""
    kind: str  # Pflicht, Vorliebe oder Freitext
    field: str
    value: object
    text: str
    op: str = ""
    weight: str = ""

    @property
    def slot(self) -> tuple[str, str]:
        return self.field, self.op

    def source(self) -> str:
        """Datenfeld und Wert, wie sie im Protokoll stehen."""
        if self.field.startswith("preferences."):
            return f"{self.field} = {self.weight}"
        return f"{self.field} {self.op if self.field in rules.ATTRIBUTES else '='} {json.dumps(self.value, ensure_ascii=False)}"


def split(text: str) -> list[tuple[str, str]]:
    """(Satzteil, ganzer Satz) in der Reihenfolge des Auftrags."""
    return [(part.strip(" .,;:!?"), sentence) for sentence in SENTENCES.split(text) for part in CLAUSES.split(sentence)
            if part.strip(" .,;:!?")]


def number(text: str) -> float:
    return NUMBER_WORDS[text.lower()] if text.lower() in NUMBER_WORDS else rules.numbers_in(text).pop()


def measures(text: str) -> list[tuple[str, set[float], str]]:
    """Alle Zahlen mit Einheit als (Größe, mögliche Werte, Wortlaut)."""
    found = []
    for match in MEASURE.finditer(text):
        if match["euro"]:
            found.append(("Geld", {number(match["euro"])}, match[0]))
        else:
            _, quantity, convert = next(unit for i, unit in enumerate(UNITS) if match[f"u{i}"])
            found.append((quantity, convert(number(match["number"])), match[0]))
    return found + [("Tage", {days}, word) for word, days in DAY_WORDS.items() if re.search(rf"\b{word}\b", text, re.I)]


def mentions(item: Item, clause: str) -> bool:
    """Steht die Angabe in diesem Satzteil? Verglichen werden Wert und Einheit, Name, Farbe oder Stichwort."""
    field, value = item.field, item.value
    if item.kind == "Freitext":
        stems = [word[:6] for word in re.findall(r"\w{4,}", str(value).lower())]
        return bool(stems) and all(re.search(rf"\b{stem}", clause, re.I) for stem in stems)
    if field in ("product_name", "brand"):
        return re.search(rf"(?<!\w){re.escape(str(value))}(?!\w)", clause, re.I) is not None
    if field == "color":
        words = [word for word, color in {**rules.COLORS, **ENGLISH_COLORS}.items() if color.casefold() == str(value).casefold()]
        return bool(words) and re.search(rf"\b(?:{'|'.join(words)})\w{{0,3}}\b", clause, re.I) is not None
    if field == "rating_tradeoff":
        return rules.RATING_STEP.search(clause) is not None
    if field == "priority_order":
        return rules.EQUAL_CRITERION.search(clause) is not None
    if type(value) not in (int, float):  # Vorlieben und Ja/Nein-Merkmale
        return field.removeprefix("preferences.") in TOPIC and TOPIC[field.removeprefix("preferences.")].search(clause) is not None
    if field == "delivery_day_value_cents":
        value = value / 100
    if any(quantity == QUANTITY.get(field) and any(math.isclose(value, other) for other in values)
           for quantity, values, _ in measures(clause)):
        return True
    if field == "wireless_output_w" and value in (0, 1):  # „kabellos laden“ ohne Wattzahl
        return TOPIC[field].search(clause) is not None and not measures(clause)
    if field in ("min_seller_rating", "usb_c_output_ports", "usb_a_output_ports"):  # Einheit steht nicht an der Zahl
        words = {float(NUMBER_WORDS[word]) for word in re.findall(r"\w+", clause.lower()) if word in NUMBER_WORDS}
        return TOPIC[field].search(clause) is not None and value in rules.numbers_in(clause) | words
    return False


def remarks(item: Item, found: list[tuple[str, str]]) -> list[str]:
    """Woran die Zuordnung zweifelhaft sein kann. Ohne Hinweis ist sie nicht automatisch richtig."""
    notes = ["mehrere Textstellen, das Programm wählt keine aus"] if len(found) > 1 else []
    checks = set()
    for clause, sentence in found:
        upper, lower = UPPER_PHRASE.search(clause), LOWER_PHRASE.search(clause)
        rest = UPPER_PHRASE.sub(" ", LOWER_PHRASE.sub(" ", clause))
        negated = NEGATION.search(rest) is not None
        if negated and item.value is not False:
            checks.add("Textstelle enthält eine Verneinung oder „egal“")
        if item.value is False and not negated:
            checks.add("Textstelle enthält keine Verneinung")
        is_upper, is_lower = bool(upper or UPPER.search(rest)), bool(lower or LOWER.search(rest))
        if item.op == "max" and is_lower and not is_upper:
            checks.add("Textstelle klingt nach einer Untergrenze")
        if item.op == "min" and is_upper and not is_lower:
            checks.add("Textstelle klingt nach einer Obergrenze")
        if type(item.value) in (int, float) and item.field in SIMILAR:
            topic, similar = TOPIC.get(item.field), SIMILAR[item.field]
            if similar.search(clause) and not (topic and topic.search(clause)):
                checks.add("Textstelle nennt ein ähnliches, aber anderes Merkmal")
            elif topic and not topic.search(sentence):
                checks.add("Textstelle nennt nur den Wert, nicht das Merkmal")
    return notes + sorted(checks)


# ---------------------------------------------------------------------------
# Vorgaben und ihre Herkunft
# ---------------------------------------------------------------------------

def restore_policy(data: dict) -> rules.Policy:
    """Die im Protokoll gespeicherten Vorgaben wieder als Policy."""
    known = {name: value for name, value in data.items() if name in rules.Policy.__dataclass_fields__}
    rating = known.get("rating_tradeoff")
    return rules.Policy(**{
        **known, "required": [rules.Condition(**item) for item in data["required"]],
        "preferences": [tuple(item) for item in data["preferences"]],
        "wishes": [(rules.Condition(**item), weight) for item, weight in data["wishes"]],
        "rating_tradeoff": rules.RatingTradeoff(**rating) if rating else None})


def model_policy(raw: dict) -> rules.Policy:
    """Die Vorgaben des Modells ohne jede Prüfung, nur in derselben Form."""
    def condition(record: dict) -> rules.Condition:
        return rules._read_condition(record) or rules.Condition(record["attribute"], record["op"], record["value"])

    limits = ("max_total_price_eur", "max_delivery_days", "min_seller_rating", "delivery_day_value_cents")
    return rules.Policy(
        product_name=(raw.get("product_name") or "").strip() or None, brand=(raw.get("brand") or "").strip() or None,
        **{name: raw.get(name) for name in limits}, uncheckable=raw.get("uncheckable_requirements") or [],
        required=[condition(record) for record in raw.get("required_attributes") or []],
        preferences=[(record["criterion"], record["weight"]) for record in raw.get("preferences") or []],
        wishes=[(condition(record), record["weight"]) for record in raw.get("wished_attributes") or []])


def items(policy: rules.Policy) -> list[Item]:
    """Alle Vorgaben einer Policy als Liste, jede nur einmal."""
    found = []
    for name, label in (("product_name", "Produkt"), ("brand", "Marke")):
        if value := getattr(policy, name):
            found.append(Item("Pflicht", name, value, f"{label} {value}"))
    if (value := policy.max_total_price_eur) is not None:
        found.append(Item("Pflicht", "max_total_price_eur", value,
                          f"höchstens {rules.format_euro(rules.to_cents(value))} inkl. Versand", "max"))
    if (value := policy.max_delivery_days) is not None:
        found.append(Item("Pflicht", "max_delivery_days", value, f"Lieferung in höchstens {rules.format_days((value,) * 2)}", "max"))
    if (value := policy.min_seller_rating) is not None:
        found.append(Item("Pflicht", "min_seller_rating", value,
                          f"Händlerbewertung mindestens {rules.format_number(value)}", "min"))
    found += [Item("Pflicht", item.attribute, item.value, item.text(), item.op) for item in policy.required]
    if (value := policy.delivery_day_value_cents) is not None:
        found.append(Item("Vorliebe", "delivery_day_value_cents", value,
                          f"{rules.format_euro(value)} Aufpreis pro eingespartem Werktag"))
    if rating := policy.rating_tradeoff:
        found.append(Item("Vorliebe", "rating_tradeoff", f"{rating.cents} Cent je {rules.format_number(rating.points)} Punkte",
                          f"{rules.format_euro(rating.cents)} Aufpreis pro {rules.format_number(rating.points)} Punkte "
                          "besserer Händlerbewertung"))
    if policy.priority_order:
        found.append(Item("Vorliebe", "priority_order", " → ".join(policy.priority_order),
                          "Reihenfolge " + " → ".join(rules.LABELS[name][0] for name in policy.priority_order)))
    found += [Item("Vorliebe", f"preferences.{name}", None, f"{rules.LABELS[name][0]}, Gewicht {weight} ({rules.WEIGHTS[weight]})",
                   weight=weight) for name, weight in policy.preferences]
    found += [Item("Vorliebe", item.attribute, item.value, f"{item.text()}, Gewicht {weight} ({rules.WEIGHTS[weight]})",
                   item.op, weight) for item, weight in policy.wishes]
    found += [Item("Freitext", "uncheckable_requirements", text, f"{text} (nicht durch das Programm prüfbar)")
              for text in policy.uncheckable]
    unique: dict[tuple, Item] = {}
    for item in found:
        unique.setdefault((*item.slot, str(item.value)), item)
    return list(unique.values())


def assignments(raw: dict, policy: rules.Policy) -> list[tuple[Item, str]]:
    """Jede Vorgabe mit ihrer Herkunft. Zuerst die gültigen, danach was das Programm nicht übernommen hat."""
    model, result = items(model_policy(raw)), []
    final = items(policy)
    for item in final:
        same = next((other for other in model if (other.slot, other.value) == (item.slot, item.value)), None)
        changed = same or next((other for other in model if other.slot == item.slot and not any(
            (other.slot, other.value) == (kept.slot, kept.value) for kept in final)), None)
        if item.kind == "Freitext" and changed is not same:
            changed = None  # mehrere Freitexte haben dasselbe Feld und sind keine Änderung voneinander
        if changed:
            model.remove(changed)
        if changed is None:
            origin = "vom Programm aus dem Auftrag gelesen" if item.field in ("priority_order", "rating_tradeoff") \
                else "vom Programm ergänzt"
        elif (changed.kind, changed.value, changed.weight) == (item.kind, item.value, item.weight):
            origin = "vom Modell"
        else:
            origin = f"vom Programm geändert, Modell: {changed.kind} {changed.text}"
        result.append((item, origin))
    # Diese Vorlieben zählen weiter, nur nicht mehr als Gewicht.
    covered = {f"preferences.{name}" for name in (
        *policy.priority_order, *(["total_price"] if policy.has_fixed_tradeoff else []),
        *(["delivery_time"] if policy.delivery_day_value_cents is not None else []),
        *(["seller_rating"] if policy.rating_tradeoff else []))}
    replacement = "Reihenfolge" if policy.priority_order else "Aufpreis"
    return result + [(item, f"vom Modell, vom Programm durch {'die' if policy.priority_order else 'den'} {replacement} ersetzt"
                      if item.field in covered else "vom Modell, vom Programm verworfen") for item in model]


def passages(item: Item, order: str) -> list[tuple[str, str]]:
    return [(clause, sentence) for clause, sentence in split(order) if mentions(item, clause)]


def unassigned(order: str, listed: list[Item]) -> list[str]:
    """Zahlen mit Einheit, die zu keiner Vorgabe passen: überlesen, widersprüchlich oder unwichtig."""
    found = []
    for clause, _ in split(order):
        used = [item for item in listed if mentions(item, clause)]
        if any(item.field == "rating_tradeoff" for item in used):
            continue
        for quantity, values, wording in measures(clause):
            if not any(QUANTITY.get(item.field) == quantity and type(item.value) in (int, float) and any(
                    math.isclose(item.value / (100 if item.field == "delivery_day_value_cents" else 1), value)
                    for value in values) for item in used):
                found.append(f"„{wording}“ in „{clause}“")
    return found


def assignment_lines(run: dict) -> list[str]:
    """Auftrag -> Vorgabe -> Datenfeld -> Herkunft."""
    lines = ["ZUORDNUNG ZUM AUFTRAG",
             "  Die Textstellen sucht das Programm. Sie zeigen, wo eine Angabe steht, und beweisen kein richtiges Verständnis."]
    if run["settings"]["mode"] == "model":
        lines.append("  Modus model: Das Modell arbeitet mit seinen eigenen Vorgaben. Was das Programm ergänzt, ändert oder "
                     "verwirft, beeinflusst seine Wahl nicht.")
    found = assignments(run["policy_raw"], restore_policy(run["policy"]))
    for item, origin in found:
        places = passages(item, run["order"])
        lines += [f"  {item.kind:<9} " + (" | ".join(f"„{clause}“" for clause, _ in places) or "keine passende Textstelle gefunden"),
                  f"            -> {item.text}", f"               {item.source()} | {origin}"]
        lines += [f"            Bitte lesen: {note}." for note in remarks(item, places)]
    lines += [f"  Keiner Vorgabe zugeordnet: {text}" for text in unassigned(run["order"], [item for item, _ in found])]
    return lines


# ---------------------------------------------------------------------------
# Rechnung und Entscheidung
# ---------------------------------------------------------------------------

def _offer(item: dict) -> rules.Offer:
    """Ein Angebot aus der gespeicherten Rangfolge. In die Rechnung geht nur der Gesamtpreis ein, nie ein Teil davon."""
    days = item["delivery_days_max"]
    return rules.Offer(item["offer_id"], item["product_id"], item["product"], None, item["seller"], item["total_cents"],
                       None if item["total_cents"] is None else 0, None if days is None else (days, days),
                       item["seller_rating"], True, item["attributes"])


def calculation(ranking: list[dict], policy: rules.Policy) -> dict[str, str] | None:
    """Rechnung je Angebot. None, wenn die heutigen Regeln nicht genau die Werte und die Reihenfolge im Protokoll ergeben."""
    try:
        offers = [_offer(item) for item in ranking]
        scores, ranked = rules.preference_scores(offers, policy), rules.rank(offers, policy)
    except (KeyError, TypeError):  # Protokoll in einem älteren Format
        return None
    metric = "comparison_total_cents" if policy.has_fixed_tradeoff else "score"
    if [(value, offer.offer_id) for value, offer in ranked] != [(item.get(metric), item["offer_id"]) for item in ranking] or any(
            scores[item["offer_id"]] != item.get("score") for item in ranking):
        return None

    # Je Kriterium einzeln mit derselben Funktion. So gibt es keine zweite Formel, die abweichen könnte.
    parts = [(rules.LABELS[name][0], weight, rules.preference_scores(offers, rules.Policy(preferences=[(name, weight)])))
             for name, weight in policy.preferences]
    parts += [(item.text(), weight, rules.preference_scores(offers, rules.Policy(wishes=[(item, weight)])))
              for item, weight in policy.wishes]
    texts = {}
    for value, offer in ranked:
        points = " + ".join(f"{label} {shares[offer.offer_id]:.2f} × {rules.WEIGHTS[weight]}" for label, weight, shares in parts)
        if parts:
            points = f"({points}) / {sum(rules.WEIGHTS[weight] for _, weight, _ in parts)} = {scores[offer.offer_id]:.2f}"
        if policy.has_fixed_tradeoff:
            text = f"Gesamtpreis {rules.format_euro(offer.total_cents)}"
            if (rate := policy.delivery_day_value_cents) is not None:
                extra = rules._comparison_total(offer, rules.Policy(delivery_day_value_cents=rate)) - offer.total_cents
                text += f" + {rules.format_euro(int(extra))} für Lieferung in {rules.format_days(offer.delivery_days)}"
            if policy.rating_tradeoff:
                extra = rules._comparison_total(offer, rules.Policy(rating_tradeoff=policy.rating_tradeoff)) - offer.total_cents
                text += f" + {rules.format_euro(round(extra))} für Bewertung {rules.format_number(offer.seller_rating)}"
            text += f" = {rules.format_euro(value)}"
        elif policy.priority_order:
            values = {"total_price": rules.format_euro(offer.total_cents), "delivery_time": rules.format_days(offer.delivery_days).replace("Werktagen", "Werktage"),
                      "seller_rating": "keine Angabe" if offer.seller_rating is None else rules.format_number(offer.seller_rating)}
            text = ", dann ".join(f"{rules.LABELS[name][0]} {values[name]}" for name in policy.priority_order)
        else:
            text, points = points or "keine Vorliebe", ""
        texts[offer.offer_id] = text + (f"; bei Gleichstand {points}" if points else "")
    return texts


def decision_lines(run: dict) -> list[str]:
    """Wahl des Modells, Beanstandungen und Rechnung des Programms, soweit im Protokoll."""
    lines, mode, evaluation = [], run["settings"]["mode"], run.get("evaluation")
    if attempts := run.get("attempts"):
        lines += ["", "WAHL DES MODELLS" + (" (Prüfung nur protokolliert, nicht angewendet)" if mode == "model" else "")]
        for count, attempt in enumerate(attempts, 1):
            choice = attempt["decision"]
            lines.append(f"  {count}. Versuch: {choice.get('offer_id') if choice['result'] == 'recommendation' else 'kein passendes Angebot'}")
            lines += [f"     Vom Programm beanstandet: {text}" for text in attempt.get("problems") or []]
    for rejected in (run.get("answer") or {}).get("rejected") or []:
        lines += ["", "VERWORFENER BEGRÜNDUNGSTEXT DES MODELLS", f"  {rejected['text'] or '(leer)'}"]
    if evaluation and evaluation["ranking"]:
        policy, ranking = restore_policy(run["policy"]), evaluation["ranking"]
        lines += ["", "RECHNUNG DES PROGRAMMS"]
        texts = calculation(ranking, policy)
        if texts is None:
            return lines + ["  Keine Aufschlüsselung: Die heutigen Regeln ergeben nicht genau die gespeicherten Werte, oder das Protokoll ist zu alt."]
        if policy.preferences or policy.wishes:
            lines.append("  Je Kriterium 1 für das beste und 0 für das schlechteste passende Angebot, mal Gewicht.")
        lines += [f"  {item['offer_id']}: {texts[item['offer_id']]}" for item in ranking[:5]]
    elif mode == "model" and attempts:
        lines.append("  Es gibt keine Rechnung des Programms: Im Modus model vergleicht allein das Modell die Angebote.")
    if run["result"]["status"] == "technischer_fehler" and run.get("llm_calls"):
        text = run["llm_calls"][-1].get("text")  # fehlt in Protokollen vor dem 26.12.2026
        if text:
            lines += ["", "LETZTE ANTWORT DES MODELLS", f"  {text[:500]}{' … (gekürzt, ganz im Protokoll)' if len(text) > 500 else ''}"]
    return lines
