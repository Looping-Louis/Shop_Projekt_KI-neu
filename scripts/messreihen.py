"""Messreihen V1 bis V6 starten, fortsetzen und auswerten.

Aufruf aus dem Projektverzeichnis, Ollama läuft (siehe docs/versuchsplan.md):

    .venv/bin/python scripts/messreihen.py status                 # was ist fertig, was fehlt, wie lange noch?
    .venv/bin/python scripts/messreihen.py start v1-qwen          # eine Reihe starten oder fortsetzen
    .venv/bin/python scripts/messreihen.py start lokal            # alle kostenlosen Pflichtreihen nacheinander
    .venv/bin/python scripts/messreihen.py start v1-qwen --dry-run    # nur den Befehl zeigen
    .venv/bin/python scripts/messreihen.py start v1-luna --paid --limit 1   # kostenpflichtig, erst ein Lauf
    .venv/bin/python scripts/messreihen.py auswertung v1

SERIES legt jede Reihe vollständig fest, auch die Umgebungsvariablen. Einstellungen aus der Shell gelten nicht.
Abbrechen geht jederzeit mit Ctrl+C. Fertige Läufe bleiben, der angefangene wird beim nächsten Start wiederholt.

Eine Reihe startet nur mit committetem Code und nur, wenn die vorhandenen Läufe aller Reihen damit vergleichbar sind:
gleicher Code, gleiche Versionen, gleiche Modelleinstellungen. Ist das Modell oder der Shop nicht erreichbar, hält sie an. Solche Ausfälle bleiben als Protokoll liegen, zählen aber nicht.
"""

import argparse
import asyncio
import json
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
from agent_llm import DEFAULT_BASE_URL, LUNA_MODEL, OPENAI_BASE_URL, Llm, LlmError, LlmSettings  # noqa: E402

RESULTS_DIR = ROOT / "ergebnisse"
REPEAT = 3
WEBSITE_PORT = 5055  # eigener Port, damit nicht aus Versehen eine andere laufende Website gemessen wird
QWEN, LLAMA = "qwen3.5:9b", "llama3.1:8b"
FULL, SUBSET, WORDINGS = "testsatz.json", "testsatz_teilmenge.json", "testsatz_formulierung.json"
OLLAMA_STATE = ("ollama", "model_digest", "context_length")  # aus agent_llm.model_server()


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
    return RESULTS_DIR / SERIES[name].model.replace(":", "-") / name


def load_orders(name: str) -> list[dict]:
    return json.loads((ROOT / SERIES[name].orders).read_text(encoding="utf-8"))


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
    return ["--orders", series.orders, "--repeat", str(REPEAT), *access, "--mode", series.mode, "--model", series.model,
            "--runs-dir", str(folder(name).relative_to(ROOT) if folder(name).is_relative_to(ROOT) else folder(name))]


def is_outage(run: dict) -> bool:
    return bool((run.get("error") or {}).get("outage"))


def load_series(name: str) -> list[dict]:
    return auswertung.load_runs(sorted(folder(name).glob("*.json")))


def missing(name: str, runs: list[dict]) -> list[tuple[dict, int]]:
    """Fehlende Läufe als (Auftrag, Nummer der Wiederholung)."""
    done = Counter(run["order_id"] for run in runs if not is_outage(run))
    return [(item, number) for item in load_orders(name) for number in range(done[item["id"]] + 1, REPEAT + 1)]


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
    return {**agent.library_versions(), **agent.code_state(),
            **agent.model_server(LlmSettings.from_env(SERIES[name].model))}


def shared_versions(name: str, other: str, versions: dict) -> dict:
    """Welche Versionen auch in der anderen Reihe gelten müssen. Verschiedene Modelle haben verschiedene Kennungen,
    und das kommerzielle Modell läuft nicht über Ollama."""
    one, two = SERIES[name], SERIES[other]
    free = set(OLLAMA_STATE) if one.paid or two.paid else {"model_digest"} if one.model != two.model else set()
    return {key: value for key, value in versions.items() if key not in free}


def differences(old: dict, wanted: dict) -> list[str]:
    """Abweichungen vom Sollstand. Eine fehlende Angabe gilt nicht als gleich."""
    return [f"{key}: {old.get(key, 'unbekannt')} statt {value}" for key, value in wanted.items()
            if key not in old or old[key] != value]


async def conflicts(name: str, versions: dict) -> list[str]:
    """Vorhandene Läufe aller Reihen, die nicht mit neuen Läufen dieser Reihe vergleichbar wären.

    Unterscheiden dürfen sich Reihen nur in dem, was SERIES festlegt. Alle übrigen Einstellungen und Versionen müssen
    gleich sein, weil Läufe einer Reihe auch als Vergleich für andere zählen.
    """
    found = []
    for other in SERIES:
        if runs := [run for run in load_series(other) if not is_outage(run)]:
            settings, wanted = await expected_settings(other), shared_versions(name, other, versions)
            for run in runs:
                texts = differences(run["settings"], settings) + differences(run.get("versions") or {}, wanted)
                found += [f"{other}/{run['file']}: {text}" for text in texts]
    return found


# ---------------------------------------------------------------------------
# Starten
# ---------------------------------------------------------------------------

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


async def run_series(name: str, limit: int | None) -> int:
    """0: vollständig oder Limit erreicht, 1: angehalten."""
    series, args = SERIES[name], agent.parse_args(agent_arguments(name))
    todo = missing(name, load_series(name))
    print(f"\n{name}: {series.question}. Es fehlen {len(todo)} von {len(load_orders(name)) * REPEAT} Läufen.")
    if not todo:
        return 0
    with website(series):
        if not await ready(series):
            print("Angehalten, der Kurzcheck ist nicht bestanden.")
            return 1
        versions = current_versions(name)
        if not series.paid and (unknown := [key for key in OLLAMA_STATE if not versions.get(key)]):
            print(f"Angehalten, Ollama nennt nicht: {', '.join(unknown)}. Ohne diese Angaben wären die Läufe nicht "
                  "vergleichbar.")
            return 1
        if found := await conflicts(name, versions):
            print("Angehalten, vorhandene Läufe wären mit neuen nicht vergleichbar:", *found[:5], sep="\n  - ")
            print("Entweder den alten Stand wiederherstellen oder die alten Ordner umbenennen und neu messen.")
            return 1
        for item, number in todo[:limit]:
            # Geänderter Code oder ein neu gestartetes Ollama würde sofort wirken.
            if changed := differences(current_versions(name), versions):
                print("Angehalten, der Stand hat sich während der Reihe geändert:", *changed, sep="\n  - ")
                return 1
            run = await agent.execute_item(item, number, args)
            if is_outage(run):
                print(f"Angehalten: {run['error']['message']}\nDer Lauf zählt nicht. Nach der Behebung denselben Befehl "
                      "noch einmal starten.")
                return 1
    calls = [call for run in load_series(name) for call in run["llm_calls"]]
    print(f"{name}: {len(load_orders(name)) * REPEAT - len(todo[limit:] if limit else [])} Läufe vorhanden, bisher "
          f"{sum(call['prompt_tokens'] or 0 for call in calls)} Eingabe- und "
          f"{sum(call['completion_tokens'] or 0 for call in calls)} Ausgabetoken.")
    return 0


def start(names: list[str], limit: int | None, paid: bool, dry_run: bool) -> int:
    if dry_run:
        for name in names:
            variables = " ".join(f"{key}={shlex.quote(value)}" for key, value in environment(SERIES[name]).items())
            print(f"# {name}: {SERIES[name].question}\n{variables} \\\n  .venv/bin/python agent.py "
                  f"{shlex.join(agent_arguments(name))}")
        return 0
    if any(SERIES[name].paid for name in names) and not (paid and os.environ.get("LLM_API_KEY")):
        print("Diese Reihe kostet Geld. Nötig sind --paid und der Schlüssel in LLM_API_KEY.", file=sys.stderr)
        return 2
    state = agent.code_state()
    if state["code"] is None or state["code_changed"]:
        print("Code oder Daten sind nicht committet. Ohne eindeutigen Stand startet keine Messreihe (git status).",
              file=sys.stderr)
        return 2
    if shutil.which("caffeinate"):  # macOS: kein Ruhezustand, solange dieses Programm läuft
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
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
    state = agent.code_state()
    print(f"Codestand {state['code'] or 'unbekannt'}{', NICHT COMMITTET' if state['code_changed'] else ''}\n")
    print(f"{'Reihe':<12}{'Läufe':>8}{'techn. Fehler':>15}{'Ausfälle':>10}{'noch ca.':>10}  Codestand   Frage")
    remaining = 0.0
    for name, series in SERIES.items():
        runs = load_series(name)
        valid = [run for run in runs if not is_outage(run)]
        todo = len(missing(name, runs))
        seconds = sum(run["seconds"] for run in valid) / len(valid) if valid else series.seconds
        remaining += 0 if series.optional else todo * seconds
        codes = ", ".join(sorted({str((run.get("versions") or {}).get("code")) for run in valid})) or "–"
        notes = " (kostenpflichtig)" if series.paid else " (optional)" if series.optional else ""
        print(f"{name:<12}{len(valid):>4}/{len(load_orders(name)) * REPEAT:<3}"
              f"{sum(run['result']['status'] == agent.ERROR for run in valid):>15}{len(runs) - len(valid):>10}"
              f"{todo * seconds / 3600:>8.1f} h  {codes:<11} {series.question}{notes}")
    print(f"\nOhne optionale Reihen noch etwa {remaining / 3600:.0f} Stunden.")
    return 0


def evaluate(name: str) -> int:
    names, orders, options = EVALUATIONS[name]
    for part in names:
        if not SERIES[part].optional and (todo := missing(part, load_series(part))):
            print(f"**Achtung:** {part} ist unvollständig, es fehlen {len(todo)} Läufe.\n")
    paths = [str(path) for part in names for path in sorted(folder(part).glob("*.json"))]
    if not paths:
        print("Noch keine Läufe vorhanden.", file=sys.stderr)
        return 1
    return auswertung.main([*paths, "--orders", str(ROOT / orders), "--only-orders", "--errors", *options])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Messreihen V1 bis V6 starten, fortsetzen und auswerten.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Fortschritt aller Reihen")
    starter = commands.add_parser("start", help="Reihen starten oder fortsetzen")
    starter.add_argument("names", nargs="+", choices=[*SERIES, "lokal"], metavar="REIHE",
                         help=f"{', '.join(SERIES)} oder lokal (alle kostenlosen Pflichtreihen)")
    starter.add_argument("--limit", type=int, help="höchstens so viele neue Läufe je Reihe")
    starter.add_argument("--paid", action="store_true", help="kostenpflichtige Aufrufe erlauben")
    starter.add_argument("--dry-run", action="store_true", help="nur die Befehle zeigen, nichts starten")
    commands.add_parser("auswertung", help="Tabellen einer Versuchsreihe").add_argument("name", choices=EVALUATIONS)
    args = parser.parse_args(argv)
    if args.command == "status":
        return status()
    if args.command == "auswertung":
        return evaluate(args.name)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit muss mindestens 1 sein.")
    local = [name for name, series in SERIES.items() if not (series.paid or series.optional)]
    names = list(dict.fromkeys(name for given in args.names for name in (local if given == "lokal" else [given])))
    try:
        return start(names, args.limit, args.paid, args.dry_run)
    except LlmError as error:
        print(f"Konfigurationsfehler: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nAbgebrochen. Fertige Läufe sind gespeichert, derselbe Befehl setzt die Reihe fort.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
