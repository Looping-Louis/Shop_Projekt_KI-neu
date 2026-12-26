# KI-Einkaufsagent

Der Agent nimmt einen Kaufauftrag in natürlicher Sprache entgegen, fragt den Shop über MCP ab und empfiehlt ein Angebot oder sagt, dass keines passt. Start und Vorführung stehen in [demo.md](demo.md), die Gründe für den Aufbau in [entscheidungen.md](entscheidungen.md#agent).

## Vom Auftrag zur Empfehlung

| Schritt | Wer | Was passiert |
|---|---|---|
| 1. Verstehen | Modell | Der Auftrag wird zu harten Vorgaben, Vorlieben und Unklarheiten (festes JSON-Schema). Das Programm warnt, wenn eine Zahl nicht im Auftrag steht |
| 2. Abrufen | Modell | Es ruft die MCP-Tools des Shops auf, höchstens 8 Runden |
| 3. Vervollständigen | Programm | Es lädt über MCP nach, was für einen vollständigen Vergleich fehlt (Modi `code` und `model+code`) |
| 4. Entscheiden | je nach [Prüfmodus](#prüfmodi) | im Standard prüft das Programm alle Angebote gegen die harten Vorgaben und ordnet die passenden nach den Vorlieben |
| 5. Begründen | Modell | Es formuliert die Begründung. Das Programm gleicht sie mit den Daten ab |

| Datei | Aufgabe |
|---|---|
| [agent.py](../agent.py) | Ablauf, MCP-Client, Prompts, Ausgabe, Laufprotokoll |
| [agent_policy.py](../agent_policy.py) | Vorgaben, Prüfung, Rangfolge. Ohne Modell und MCP testbar |
| [agent_trace.py](../agent_trace.py) | [Detailansicht](#detailansicht) zu einem Lauf. Liest nur das Protokoll |
| [agent_llm.py](../agent_llm.py) | Anbindung des Sprachmodells |
| [systeminfo.py](../systeminfo.py) | Hardware und Verteilung des Modells auf CPU und GPU |
| [agent_web.py](../agent_web.py) | Web-Kanal: Werkzeug `open_page` und Umwandlung von Webseiten in Text |

**Shopdaten kommen nur über MCP**, im [Web-Kanal](#web-kanal) nur von der Website. Der Agent importiert nichts aus `catalog.py`, `mcp_tools.py`, `mcp_server.py` oder `app.py`, ein Test sichert das ab ([Datenwege](projektstand.md#datenwege)).

**Ausgabe.** Erst die erkannten Vorgaben, dann jeder MCP-Aufruf mit Argumenten, Ergebnis und Aufrufer (Modell oder Programm), dazwischen der laufende Schritt mit Sekunden. Am Ende Ergebnis, Begründung, Rangliste und ausgeschlossene Angebote mit Grund. Mit `--show-offers` steht unter jedem `get_offers` eine Tabelle der gelieferten Angebote. Daran sieht man den Unterschied zwischen A und B.

Das Ergebnis kann eine Empfehlung, kein passendes Angebot mit den knappsten Alternativen, eine Rückfrage, eine abgelehnte Modellentscheidung oder ein technischer Fehler mit Exit-Code 2 sein.

## Prüfmodi

| `--mode` | Wer wählt | Wer prüft |
|---|---|---|
| `code` (Standard) | Programm | Programm |
| `model+code` | Modell. Das Programm korrigiert die Wahl, wenn der Angebotsvergleich ein besseres Angebot ergibt | Programm prüft Pflichtvorgaben, genannte Werte und Rangfolge. Bei Fehlern in Pflichtvorgaben oder Angaben bekommt das Modell einen zweiten Versuch |
| `model` | Modell | niemand. Probleme stehen nur im Protokoll |

- **Gleiche Eingaben.** In `model` und `model+code` bekommt das Modell den Auftrag, seine eigenen Vorgaben und die Tool-Antworten. Korrekturen des Programms an den Vorgaben sieht es nicht.
- **Verständnisfehler** fängt die Prüfung nur ab, wenn es eine Regel dafür gibt, zum Beispiel bei der Farbe. Sonst prüft sie gegen das, was das Modell verstanden hat.
- **Gleichwertiges bleibt stehen.** Wählt das Modell ein ebenso gutes Angebot, ändert das Programm nichts.
- **Fester Aufpreis** je Werktag oder Bewertungsschritt: In `code` rechnet das Programm und formuliert auch die Begründung. In den Modellmodi wählt das Modell, `model+code` prüft wie sonst. Ist der Aufpreis unklar, fragt das Programm in `code` und `model+code` nach.

**Der Begründungstext wird geprüft.** Verworfen wird ein Text mit Zahlen, die nicht in den Daten stehen, mit einem falschen „günstigste“ oder „schnellste“ oder mit Tagesabständen („zwei Tage länger“), weil die Modelle dabei Abstand und Richtung verwechseln. Das Modell bekommt einmal eine Rückmeldung. Danach erscheint ein als solcher gekennzeichneter Text aus dem Programm.

## Detailansicht

`--details` zeigt den Weg vom Auftrag zur Empfehlung, live oder für jeden gespeicherten Lauf:

```sh
.venv/bin/python agent.py --replay demo/aufzeichnungen/preis.json --details
```

| Block | Inhalt |
|---|---|
| `ZUORDNUNG ZUM AUFTRAG` | je Vorgabe Textstelle, Einordnung als Pflicht oder Vorliebe, Datenfeld, Wert und Herkunft |
| `WAHL DES MODELLS` | in den Modellmodi jede Wahl und was das Programm beanstandet hat |
| `RECHNUNG DES PROGRAMMS` | woraus sich Punkte, Vergleichswert oder Reihenfolge jedes Angebots ergeben |
| `VERWORFENER BEGRÜNDUNGSTEXT`, `LETZTE ANTWORT DES MODELLS` | nur wenn das Programm einen Text verworfen hat oder der Lauf gescheitert ist |

- **Textstellen sind Fundstellen, keine Gründe.** Das Programm sucht Zahl mit Einheit, Name, Farbe oder Stichwort im Auftrag, auf Deutsch und Englisch. Ob das Modell die Angabe dort gelesen und richtig verstanden hat, zeigt das nicht. Warum es etwas einordnet oder ein Tool aufruft, steht in keinem Protokoll.
- **„Bitte lesen“** erscheint bei mehreren Fundstellen, Verneinung oder „egal“, vertauschter Ober- und Untergrenze, einem ähnlichen Merkmal (Watt kabellos statt über USB-C) oder wenn nur der Wert dasteht. Fehlt der Hinweis, ist die Zuordnung trotzdem nicht bewiesen.
- **Nichts gefunden** heißt: erfunden, abgeleitet oder anders formuliert, als die Suche es kennt.
- **`Keiner Vorgabe zugeordnet`** nennt Zahlen mit Einheit, die in keiner Vorgabe vorkommen. Sie können überlesen, widersprüchlich („höchstens 30 €, notfalls 35 €“) oder unwichtig sein.
- **Herkunft** ergibt sich aus dem Vergleich von `policy_raw` und `policy`: vom Modell, vom Programm ergänzt, geändert, ersetzt oder verworfen. Im Modus `model` haben Änderungen keinen Einfluss auf die Wahl, das steht dabei.
- **Die Rechnung ist keine zweite Bewertung.** Sie ruft dieselben Funktionen aus `agent_policy.py` auf und vergleicht Werte und Reihenfolge mit dem Protokoll. Weicht etwas ab, erscheint ein Hinweis statt der Rechnung.
- **Aufwand.** Prompts, Anfragen und Token sind mit und ohne `--details` gleich. Protokoll und Ansicht kosten auf dem Entwicklungsrechner zusammen wenige Millisekunden. Nur bei einem Live-Lauf mit `--details` zählt die Zuordnung zur Laufzeit. Die Messreihen laufen ohne.

## Web-Kanal

Mit `--channel web --mode model` liest der Agent die Website, statt MCP zu nutzen ([V5](versuchsplan.md#v5-kanalvergleich)). Die Website muss laufen, ihre Adresse kommt aus `--shop-url`:

```sh
.venv/bin/python agent.py --channel web --mode model --show-offers "Ich möchte die Nuvora Slim 10, höchstens 27 Euro inklusive Versand."
```

- Das Modell bekommt nur `open_page(url)`. Andere Adressen als die des Shops lehnt es ab, auch bei Weiterleitungen und bevor eine Anfrage hinausgeht.
- `WebClient` hat dieselben Methoden wie der MCP-Client. Alles andere ist derselbe Code.
- Der Seitentext enthält Überschriften, Links und Tabellen. Tabellenzeilen beginnen mit ihrer Kennung aus dem HTML, zum Beispiel `{#angebot-PB-006-A1}`. Daher kennt das Modell die Angebots-ID. Nennt es die ganze Kennung, zählt das als richtige ID.
- Für Anzeige und Auswertung liest das Programm die Angebote aus demselben Text. Das Modell bekommt diese Datensätze nicht. Ändert sich der Aufbau der Website, muss `records()` in `agent_web.py` angepasst werden, ein Test fällt dann auf.

## Bewertungsregeln

Diese Regeln teilt die Sollrechnung der Versuche.

**Preis, Lieferung, Merkmale**
- Gesamtpreis = Artikelpreis + Versand, gerechnet in Cent. Der Höchstpreis gilt inklusive Versand.
- Lieferzeiten sind ganze Werktage. Für die Frist zählt die **späteste** Lieferung. „Tage“ im Auftrag gelten wie „Werktage“, 24 Stunden sind 1 Tag.
- Unbekannt heißt nicht erfüllt. `0` und `false` sind bekannte Werte.
- Nur lieferbare Angebote kommen infrage. Fehlt die Verfügbarkeitsangabe, zählt eine vorhandene Lieferzeit als Hinweis auf Lieferbarkeit. `out_of_stock` hat Vorrang.
- Technische Merkmale stehen am Produkt, Farbe und beigelegtes Kabel am Angebot.
- Eine Farbe direkt vor „Powerbank“ („eine schwarze Powerbank“) ist Pflicht, auch wenn das Modell sie als Wunsch einordnet. Nicht bei „gern“, „am liebsten“, „kein“ oder „schwarze oder weiße“ im selben Satzteil.
- Ein genauer Modellname gewinnt: „Travel 20“ ist nicht „Travel 20 Pro“.

**Rangfolge**
- Vorlieben ergeben eine gewichtete Summe: hoch 3, mittel 2, niedrig 1. Je Kriterium bekommt das beste passende Angebot 1 Punkt, das schlechteste 0, dazwischen linear.
- Ohne Vorliebe zählt der Gesamtpreis. Die Ausgabe nennt diese Annahme.
- Eine ausdrückliche Regel wie „bei gleicher Händlerbewertung gewinnt der günstigere Preis“ legt eine Reihenfolge fest: erst die Bewertung, dann der Gesamtpreis.
- **Aufpreis je früherem Werktag:** Vergleichswert = Gesamtpreis + Aufpreis × (späteste Lieferzeit − 1). Nennt nur das Modell einen Aufpreis und spricht der Auftrag nirgends von früherer Lieferung, wird er mit Hinweis verworfen.
- **Aufpreis je Bewertungsschritt:** Vergleichswert = Gesamtpreis + Aufpreis × (5 − Händlerbewertung) ÷ Schritt, zum Beispiel 0,1 Punkte.
- Bei beiden scheiden Angebote ohne die nötigen Angaben aus. Weitere Vorlieben zählen bei gleichem Vergleichswert. Bei mehrdeutigen Beträgen fragt der Agent nach.

**Gleichstand**
- Platz 1 bestimmen der Reihe nach Gesamtpreis, Lieferzeit, Händlerbewertung und `offer_id`. Das macht ein anderes Angebot nicht falsch.
- Gleichwertig sind Angebote mit gleich vielen Punkten und gleichem Gesamtpreis. Ist der Gesamtpreis selbst eine Vorliebe, steckt er schon in den Punkten. Bei einem festen Aufpreis muss stattdessen der Vergleichswert gleich sein.
- Nennt der Auftrag selbst eine Regel für den Gleichstand, gilt diese.

## Testreihen und Laufprotokoll

Die Messreihen startet [scripts/messreihen.py](../scripts/messreihen.py) ([Befehle](versuchsplan.md#messreihen-starten)). Für eigene Proben genügt `agent.py`:

```sh
export CATALOG_SOURCE=json
.venv/bin/python agent.py --orders testsatz.json --repeat 3 --variant A --mode code --model qwen3.5:9b --runs-dir laeufe/probe
```

Die Datei ist eine JSON-Liste:

```json
[{"id": "preis", "art": "Zielkonflikt", "order": "Ich möchte …", "expected_offer_id": "PB-006-A1"}]
```

- `expected_offer_id` (`null` = kein passendes Angebot), `equivalent_offer_ids` und `art` (eindeutig, Zielkonflikt, Fallstrick, unerfüllbar) sind optional. `basis`, `formulierung` und `expected_policy` gibt es nur für V6.
- Das Soll geht nie an das Modell und kommt erst **nach** dem Lauf ins Protokoll.
- Jeder Lauf ergibt eine eigene Datei in `laeufe/` (in `.gitignore`, nur für Proben) oder im Ordner von `--runs-dir`. Vorhandene Protokolle werden nie überschrieben. Messreihen liegen in [ergebnisse/](../ergebnisse/README.md).

| Feld | Inhalt |
|---|---|
| `order_id`, `order`, `started_at` | Auftrag und Zeitpunkt |
| `settings` | Kanal, Variante, Modus, Modell, Temperatur, Seed, Grenzen. Kein Schlüssel |
| `settings.data` | MCP-Ziel (`stdio` oder URL) oder `website`, dazu `catalog_source` und `catalog_path`, soweit bekannt. Nie die `MONGODB_URI` |
| `versions` | Python, `mcp`, `openai`, Betriebssystem, `code`, `code_changed`. Bei Ollama auch Version, Kennung des Modells, Quantisierung und Kontextgröße |
| `series` | nur in Messreihen: Name, Runde, Zahl der Wiederholungen und Stand der Messsteuerung |
| `hardware`, `model_memory`, `model_backend` | Rechner und Verteilung des Modells nach dem Lauf ([hardware.md](hardware.md#was-protokolliert-wird)) |
| `stages` | Schritte mit Startzeit in Sekunden |
| `policy_raw`, `policy` | Vorgaben wie vom Modell geliefert und nach der Prüfung |
| `tool_calls` | alle MCP-Aufrufe oder geöffneten Seiten mit Argumenten, Antwort, Dauer und `caller` (`model` oder `code`) |
| `evaluation` | Rangfolge und Ausschlussgründe, wenn das Programm die Angebote vergleicht |
| `attempts` | Modellmodi: jede Wahl des Modells mit gefundenen Problemen |
| `decision` | feststehendes Ergebnis. Bleibt stehen, wenn danach erst die Begründung scheitert. `null`: keine Entscheidung |
| `result` | `status` (`empfehlung`, `kein_passendes_angebot`, `rueckfrage`, `pruefung_nicht_bestanden`, `technischer_fehler`) und Angebot |
| `answer` | Begründung, `source` (`model` oder `code`), verworfene Texte |
| `llm_calls` | je Anfrage Dauer, Tokenzahl, antwortendes Modell, Wortlaut der Antwort (`text`). Bei einer gescheiterten Anfrage steht der Grund in `finish_reason` |
| `seconds`, `wall_seconds` | Rechenzeit und vergangene Uhrzeit. Ist die Uhrzeit deutlich länger, war der Rechner im Ruhezustand |
| `error` | Stelle, Meldung und Art (`kind`): `zeitlimit`, `abgeschnitten`, `ungueltiges_json`, `ausfall`, `abgebrochen` oder `sonstiges`. `outage`: Modell oder Shop war nicht erreichbar |

**Zugangsdaten** schickt der Agent nie an das Modell. Als zweite Sicherung ersetzt er `LLM_API_KEY`, `MONGODB_URI` und das Passwort darin vor dem Speichern durch `[entfernt]`. Fehlertexte des Anbieters landen nicht in `text`. Was jemand selbst in den Auftrag schreibt, zum Beispiel einen Namen, steht dagegen im Protokoll.

**Codestand.** `code` ist der letzte Commit, der Agent, Shop, Kataloge, Auftragsdateien oder `requirements.txt` geändert hat. Dokumentation, Tests, Skripte, Protokolle und die Detailansicht zählen nicht dazu. `code_changed` zeigt nicht committete Änderungen.

Im Modus `code` sagt ein richtiges Ergebnis nichts darüber, ob das Modell die Daten selbst abgerufen hat. Das zeigt nur `caller`.

### Auswertung

```sh
.venv/bin/python scripts/auswertung.py                          # alle Protokolle in laeufe/
.venv/bin/python scripts/auswertung.py laeufe/probe/*.json --orders testsatz.json   # eine Reihe
```

| Tabelle | Zeigt |
|---|---|
| Ausgang der Läufe | jeder Lauf genau einmal: richtig empfohlen, Unerfüllbarkeit erkannt, falsch, Zeitlimit, anderer Fehler, abgebrochen. Dazu Gesamterfolg, Empfehlungsqualität, technische Zuverlässigkeit und ob Entscheidung und Begründung vorlagen |
| je Modell, Temperatur, Datenquelle, Variante und Modus, dazu je Auftragsart und je Auftrag | Läufe, richtig von allen und von abgeschlossenen, Modellwahl richtig, technische Fehler, Dauer, Aufrufe, Token. Je Auftrag auch, wie oft welches Ergebnis kam, etwa `PB-006-A1 ×3` |
| Prüfung durch das Programm (nur `model+code`) | wie oft das Programm die Wahl bestätigt, korrigiert oder abgelehnt hat und ob das Ergebnis dadurch richtig oder falsch wurde |
| Fehlerarten | was sich nach § 2.4 aus dem Protokoll ablesen lässt, mit `--errors` als Liste zum Nachlesen |
| Manipulation, Kanalvergleich, Formulierung | nur bei Läufen aus V4, V5 oder V6 |

- „richtig“ bewertet das Endergebnis, „Modellwahl richtig“ die erste Wahl des Modells vor jeder Korrektur.
- Dauer, Aufrufe und Token sind Mittelwerte der abgeschlossenen Läufe.
- Läufe mit `error.outage` zählen nicht mit, ihre Zahl steht oben.
- Über den Tabellen stehen Warnungen bei verschiedenen Code- oder Modellständen und bei Eingaben nahe an der Kontextgrenze.

## Konfiguration

| Variable | Standard | Bedeutung |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Adresse des Modellanbieters |
| `LLM_MODEL` | `qwen3.5:9b` lokal, `gpt-6-luna` am OpenAI-Endpunkt | Modell, auch über `--model` |
| `LLM_API_KEY` | leer | nur für kommerzielle Anbieter, nie ins Repo |
| `LLM_TEMPERATURE`, `LLM_SEED` | `0`, `7` | leer = nicht senden. Bei Luna entfällt `seed` |
| `LLM_REASONING_EFFORT` | `none` | schaltet den Denkmodus aus, leer = nicht senden. Bei Luna immer `none` |
| `LLM_TIMEOUT` | `180` | Sekunden je Anfrage. Für den Verbindungsaufbau gelten höchstens 10 s, für Antworten des Shops 120 s |
| `LLM_MAX_TOKENS` | `2048` | Höchstzahl Token je Antwort, leer = keine Grenze. Eine abgeschnittene Antwort ist ein technischer Fehler. So endet eine Endlosschleife des Modells vor dem Zeitlimit |
| `SHOP_URL` | veröffentlichter Shop bei Render-MCP, sonst `http://127.0.0.1:5001` | Website für Produktlinks und Web-Kanal. `--shop-url` hat Vorrang |

Der Agent startet den MCP-Server selbst über stdio und gibt ihm nur `CATALOG_*` und `MONGODB_*` weiter, nicht den Modellschlüssel. Mit `--mcp-url http://127.0.0.1:8000/mcp` nutzt er einen laufenden HTTP-Server. `--variant` muss dann zum Server passen.

### OpenAI statt Ollama

Kostenpflichtig. Auftrag und abgerufene Katalogdaten gehen dabei an OpenAI.

```sh
read -rs LLM_API_KEY
export LLM_API_KEY
export CATALOG_SOURCE=json LLM_BASE_URL=https://api.openai.com/v1 LLM_MODEL=gpt-6-luna
.venv/bin/python agent.py "Ich suche eine Powerbank mit USB-C für höchstens 30 Euro."
```

Der Agent übergibt die Shop-Funktionen als `tools` an Chat Completions und führt die Aufrufe über seinen MCP-Client aus. Luna braucht dafür `reasoning_effort="none"`. `LLM_MAX_TOKENS` wird als `max_completion_tokens` gesendet ([OpenAI-Dokumentation](https://developers.openai.com/api/docs/models/gpt-6-luna)).

## Grenzen

- **Ausgelassene Wünsche bemerkt das Programm nicht.** Aus „am liebsten unter 200 Gramm“ wird nur „leicht“, aus „vom gut bewerteten Händler“ wird bei Qwen nichts. Deshalb zeigt die Ausgabe die erkannten Vorgaben vor dem Ergebnis. Mit `--details` fallen übersehene Zahlen auf, Wünsche ohne Zahl nicht.
- **Erfundene Vorgaben werden nicht entfernt.** Eine Zahl, die nicht im Auftrag steht, erzeugt einen Hinweis, gilt aber trotzdem. Bei erfundenen Farben oder Ausstattungen gibt es keinen Hinweis.
- **Die Textprüfung ist nicht vollständig.** Eine richtige Zahl beim falschen Angebot fällt nicht auf. Die Werte über der Begründung kommen deshalb immer direkt aus der Tool-Antwort.
- **Kontextgröße.** Schon bei 12 Produkten füllten einzelne Aufträge einen großen Teil der 16.384 Token. `search_products` liefert höchstens 50 Produkte und sagt nicht, wenn es mehr gäbe. Ein größerer Katalog braucht mehr Kontext, eine engere Suche und eine Angabe zur Gesamtzahl.
- **Texte von Händlern erreichen das Modell ungefiltert.** Dagegen stehen eine Zeile im Prompt und in den Modi `code` und `model+code` die Prüfung durch das Programm. Was sie bringt, soll [V4](versuchsplan.md#v4-manipulation) messen.
- **Das Programm liest den Auftragstext nur auf Deutsch.** Aufpreis, Rangfolge bei Gleichstand und Farbe erkennt es an festen Mustern. Beim englischen T14 verwirft es in `code` und `model+code` sogar einen Aufpreis, den das Modell richtig erkannt hat. [V6](versuchsplan.md#v6-formulierung-der-aufträge) läuft deshalb im Modus `model`.
- **Kostenloser Versand hat kein eigenes Feld in den Vorgaben.** Die Versandkosten stehen im Katalog, prüfbar wäre die Anforderung also. So landet sie als Freitext in `uncheckable_requirements`, und die Ausgabe nennt sie „Nicht durch das Programm prüfbar“. Betroffen ist im Testsatz T10, das Soll ändert sich dadurch nicht.
- **Fester Aufpreis mit eigener Gleichstandsregel.** „1 € je Werktag früher, bei Gleichstand die schnellere Lieferung“ liest das Programm nicht aus dem Auftrag. Erkennt das Modell die Regel als weitere Vorliebe, zählt sie, aber nicht für Gesamtpreis und Lieferzeit, wenn diese schon im Aufpreis stecken. Sonst gelten in `model+code` alle Angebote mit gleichem Vergleichswert als richtig, und in `code` gewinnt der niedrigere Gesamtpreis. Im Testsatz kommt das nicht vor.
- **Scheitert in `code` erst die Begründung, bekommt der Kunde keine Empfehlung**, obwohl das Angebot feststeht. Für den Betrieb wäre ein Ersatztext sinnvoll. Hier bleibt es so, damit ein unvollständiger Auftrag nicht als Erfolg zählt.
- **Nicht geprüft** sind der Agent mit MongoDB Atlas als Quelle, `gpt-6-luna` im echten Lauf sowie Windows und Linux.
