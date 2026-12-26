# KI-Einkaufsagent

Der Agent nimmt einen Kaufauftrag in natürlicher Sprache entgegen, fragt den Shop über MCP ab und empfiehlt ein Angebot oder sagt, dass keines passt. Start und Vorführung stehen in [demo.md](demo.md).

## Vom Auftrag zur Empfehlung

| Schritt | Wer | Was passiert |
|---|---|---|
| 1. Verstehen | Modell | Der Auftrag wird zu harten Vorgaben, Vorlieben und Unklarheiten (festes JSON-Schema). Das Programm warnt, wenn eine Zahl nicht im Auftrag steht. |
| 2. Abrufen | Modell | Das Modell ruft die MCP-Tools des Shops auf, höchstens 8 Runden. |
| 3. Vervollständigen | Programm | Es lädt über MCP nach, was für einen vollständigen Vergleich fehlt (Modi `code` und `model+code`). |
| 4. Entscheiden | Programm | Es prüft alle Angebote gegen die harten Vorgaben und ordnet die passenden nach den Vorlieben. |
| 5. Begründen | Modell | Es formuliert die Begründung. Das Programm gleicht sie mit den Daten ab. |

| Datei | Aufgabe |
|---|---|
| [agent.py](../agent.py) | Ablauf, MCP-Client, Prompts, Ausgabe, Laufprotokoll |
| [agent_policy.py](../agent_policy.py) | Vorgaben, Prüfung, Rangfolge. Ohne Modell und MCP testbar |
| [agent_trace.py](../agent_trace.py) | [Detailansicht](#detailansicht) zu einem Lauf. Liest nur das Protokoll |
| [agent_llm.py](../agent_llm.py) | Anbindung des Sprachmodells |
| [systeminfo.py](../systeminfo.py) | Hardware und Verteilung des Modells auf CPU und GPU |
| [agent_web.py](../agent_web.py) | Web-Kanal: Werkzeug `open_page` und Umwandlung von Webseiten in Text |

**Shopdaten kommen nur über MCP.** Einzige Ausnahme ist der [Web-Kanal](#web-kanal) für den Kanalvergleich, dort kommen sie nur von der Website. Der Agent importiert nichts aus `catalog.py`, `mcp_tools.py`, `mcp_server.py` oder `app.py`, ein Test sichert das ab. Wie Website, MCP-Server und Agent an ihre Daten kommen, steht in [projektstand.md](projektstand.md#datenwege-und-katalogzugriff).

**Was die Ausgabe zeigt.** Erst die erkannten Vorgaben (Muss, Vorlieben). Dann jeden MCP-Aufruf mit Argumenten, Ergebnis und Aufrufer (Modell oder Programm). Zwischen den Aufrufen steht, welcher Schritt gerade läuft und seit wie vielen Sekunden, zum Beispiel „( 25 s) Modell formuliert die Begründung …“. Am Ende kommen Ergebnis, Begründung, Rangliste und ausgeschlossene Angebote mit Grund. Mit `--show-offers` steht unter jedem `get_offers` eine Tabelle der gelieferten Angebote. Daran sieht man den Unterschied zwischen A und B direkt am Aufruf: Gesamtpreis, Sortierung, Filter.

## Detailansicht

`--details` zeigt den Weg vom Auftrag zur Empfehlung, live oder für jeden gespeicherten Lauf:

```sh
.venv/bin/python agent.py --replay demo/aufzeichnungen/preis.json --details
```

| Block | Inhalt |
|---|---|
| `ZUORDNUNG ZUM AUFTRAG` | je Vorgabe die Textstelle, die Einordnung als Pflicht oder Vorliebe, Datenfeld, Wert und Herkunft |
| `WAHL DES MODELLS` | in den Modellmodi jede Wahl und was das Programm beanstandet hat |
| `RECHNUNG DES PROGRAMMS` | woraus sich Punkte, Vergleichswert oder Reihenfolge jedes Angebots ergeben |
| `VERWORFENER BEGRÜNDUNGSTEXT`, `LETZTE ANTWORT DES MODELLS` | nur wenn das Programm einen Text verworfen hat oder der Lauf gescheitert ist |

**Textstellen sind Fundstellen, keine Gründe.** Das Programm sucht Zahl mit Einheit, Name, Farbe oder Stichwort im Auftrag, auf Deutsch und Englisch. Eine Fundstelle zeigt, wo die Angabe steht. Ob das Modell sie dort gelesen und richtig verstanden hat, zeigt sie nicht. Warum das Modell etwas einordnet oder ein Tool aufruft, steht in keinem Protokoll.

- **Zweifel stehen dabei.** „Bitte lesen“ erscheint bei mehreren Fundstellen, Verneinung oder „egal“, vertauschter Ober- und Untergrenze, einem ähnlichen Merkmal (Watt kabellos statt über USB-C) oder wenn nur der Wert dasteht. Fehlt der Hinweis, ist die Zuordnung trotzdem nicht bewiesen.
- **Nichts gefunden** heißt: erfunden, abgeleitet oder anders formuliert, als die Suche es kennt.
- **`Keiner Vorgabe zugeordnet`** nennt Zahlen mit Einheit, die in keiner Vorgabe vorkommen. Sie können überlesen, widersprüchlich („höchstens 30 €, notfalls 35 €“) oder unwichtig sein.

**Herkunft** ergibt sich aus dem Vergleich von `policy_raw` und `policy`: vom Modell, vom Programm ergänzt, geändert, ersetzt oder verworfen. So werden auch Änderungen sichtbar, zu denen es keinen Hinweis gibt. Im Modus `model` haben sie keinen Einfluss auf die Wahl, das steht dann dabei.

**Die Rechnung ist keine zweite Bewertung.** Sie ruft dieselben Funktionen aus `agent_policy.py` auf, die den Lauf entschieden haben, und vergleicht Werte und Reihenfolge mit dem Protokoll. Weicht etwas ab, erscheint ein Hinweis statt der Rechnung.

**Aufwand:** Prompts und Modelleingaben sind mit und ohne `--details` gleich, zusätzliche Anfragen oder Token gibt es nicht. Das Protokoll enthält immer zusätzlich den Wortlaut der Modellantworten, bei den Aufzeichnungen geschätzt 1 bis 4 KB je Lauf. Das Schreiben eines Protokolls dauerte auf dem Entwicklungsrechner höchstens etwa 1 ms und die Detailansicht unter 1 ms, neben Antwortzeiten des Modells von vielen Sekunden. Beides liegt außerhalb der gemessenen Laufzeit, nur bei einem Live-Lauf mit `--details` zählt die Zuordnung mit. Die Messreihen laufen ohne `--details`.

## Entscheidungen

**Das Programm entscheidet, das Modell versteht und erklärt.** Rechnen und Vergleichen macht das Programm fehlerfrei, kleine Sprachmodelle nicht immer (siehe [Entwicklungsphase](vorstudien.md#wo-fehler-entstanden)). Für die Forschungsfrage „Wer prüft die Vorgaben?“ lässt sich das umschalten:

| `--mode` | Wer wählt | Wer prüft |
|---|---|---|
| `code` (Standard) | Programm | Programm |
| `model+code` | Modell. Das Programm korrigiert die Wahl, wenn der Angebotsvergleich ein besseres Angebot ergibt. | Programm prüft Pflichtvorgaben, genannte Werte und Rangfolge. Bei Fehlern in Pflichtvorgaben oder Angaben bekommt das Modell einen zweiten Versuch. |
| `model` | Modell | niemand. Probleme stehen nur im Protokoll |

In `model+code` ergänzt das Programm die MCP-Daten und berechnet die Rangfolge sowohl bei einer gültigen Empfehlung als auch bei „kein passendes Angebot“. Wählt das Modell ein gleichwertiges Angebot, bleibt seine Wahl stehen. Das Protokoll enthält die Modellentscheidung unter `attempts`, die Rangfolge unter `evaluation` und das geprüfte Ergebnis unter `result`.

Die Modi unterscheiden sich nur darin, wer wählt und wer prüft. In `model` und `model+code` bekommt das Modell dieselben Eingaben: den Auftrag, seine eigenen Vorgaben und die Tool-Antworten. Korrekturen des Programms an den Vorgaben sieht es nicht. Das Programm prüft gegen die Vorgaben, die das Modell verstanden hat. Einen Verständnisfehler fängt es deshalb nur in den Fällen ab, für die es eine Regel gibt, zum Beispiel bei der Farbe.

Bei einem festen Aufpreis pro eingespartem Werktag oder pro Verbesserung der Händlerbewertung lädt im Modus `code` das Programm die Angebote, berechnet die Rangfolge und formuliert die Begründung. In `model` und `model+code` wählt auch hier das Modell, `model+code` prüft danach wie sonst. Ist der Aufpreis unklar, fragt das Programm in `code` und `model+code` nach. In `model` entscheidet das Modell selbst.

**Der Begründungstext wird geprüft.** Verworfen wird ein Text mit Zahlen, die nicht in den Daten stehen, mit einem falschen „günstigste“ oder „schnellste“ oder mit Tagesabständen („zwei Tage länger“), weil die Modelle dabei Abstand und Richtung verwechseln. Das Modell bekommt einmal eine Rückmeldung. Danach erscheint ein Text aus dem Programm, der als solcher gekennzeichnet ist.

Das Ergebnis kann eine Empfehlung, kein passendes Angebot mit den knappsten Alternativen, eine Rückfrage, eine abgelehnte Modellentscheidung oder ein technischer Fehler mit Exit-Code 2 sein.

**Lokales Modell als Standard.** Es kostet nichts, braucht kein Internet und liefert mit festem Seed ähnliche Läufe. Andere Anbieter mit OpenAI-kompatibler Schnittstelle sind über Umgebungsvariablen einstellbar.

## Web-Kanal

Mit `--channel web --mode model` liest der Agent die Website, statt MCP zu nutzen. Das ist für den Kanalvergleich gedacht ([V5](versuchsplan.md#v5-kanalvergleich)). Die Website muss laufen, ihre Adresse kommt aus `--shop-url`:

```sh
.venv/bin/python agent.py --channel web --mode model --show-offers "Ich möchte die Nuvora Slim 10, höchstens 27 Euro inklusive Versand."
```

- Das Modell bekommt nur das Werkzeug `open_page(url)`. Es öffnet Seiten des Shops, andere Adressen lehnt es ab. Das gilt auch für Weiterleitungen: Jedes Ziel wird geprüft, bevor die Anfrage hinausgeht.
- `WebClient` hat dieselben Methoden wie der MCP-Client. Verstehen, Agentenschleife, Entscheidung, Protokoll und Anzeige sind deshalb derselbe Code.
- Der Seitentext enthält Überschriften, Links und Tabellen. Unsichtbare Teile entfallen. Tabellenzeilen beginnen mit ihrer Kennung aus dem HTML, zum Beispiel `{#angebot-PB-006-A1}`. Daher kennt das Modell die Angebots-ID.
- Für Anzeige und Auswertung liest das Programm die Angebote aus demselben Text. Das Modell bekommt diese Datensätze nicht. Ändert sich der Aufbau der Website, muss `records()` in `agent_web.py` angepasst werden. Ein Test fällt dann auf.
- Übernimmt das Modell die ganze Zeilenkennung als Angebots-ID, zählt das als richtige ID.

## Bewertungsregeln

Diese Regeln muss die Sollrechnung der Versuche teilen, sonst weichen Soll und Agent aus Definitionsgründen ab.

- Gesamtpreis = Artikelpreis + Versand, gerechnet in Cent. Der Höchstpreis gilt inklusive Versand.
- Der Katalog nennt die Lieferzeit in ganzen Werktagen (`delivery_workdays`), beide Varianten geben sie als `delivery_days_min` und `delivery_days_max` aus. Für die Frist zählt die **späteste** Lieferung. „Tage“ im Auftrag gelten wie „Werktage“, 24 Stunden sind 1 Tag.
- Unbekannt heißt nicht erfüllt. `0` und `false` sind dagegen bekannte Werte.
- Nur lieferbare Angebote kommen infrage. Fehlt bei einem Katalogangebot die Verfügbarkeitsangabe, zählt eine vorhandene Lieferzeit als Hinweis auf Lieferbarkeit. Ein ausdrückliches `out_of_stock` hat Vorrang.
- Technische Merkmale stehen am Produkt, Farbe und beigelegtes Kabel am Angebot.
- Eine Farbe direkt vor „Powerbank“ („eine schwarze Powerbank“) ist Pflicht, auch wenn das Modell sie als Wunsch einordnet. Die Ausgabe nennt das als Hinweis. Nicht bei „gern“, „am liebsten“, „kein“ oder „schwarze oder weiße“ im selben Satzteil.
- Vorlieben ergeben eine gewichtete Summe: hoch 3, mittel 2, niedrig 1. Je Kriterium bekommt das beste passende Angebot 1 Punkt, das schlechteste 0, dazwischen linear.
- Eine ausdrückliche Regel wie „bei gleicher Händlerbewertung gewinnt der günstigere Preis“ legt eine Reihenfolge fest. Das Programm vergleicht zuerst die Bewertung. Der Gesamtpreis entscheidet bei gleicher Bewertung.
- Ohne Vorliebe zählt der Gesamtpreis. Die Ausgabe nennt diese Annahme.
- Bei einem festen Aufpreis pro eingespartem Werktag vergleicht das Programm in `code` und `model+code` alle passenden Angebote über MCP. Der Vergleichswert ist der Gesamtpreis inklusive Versand plus Aufpreis mal (späteste Lieferzeit in Werktagen minus eins). Weitere Vorlieben zählen bei gleichem Vergleichswert. Angebote ohne bekannten Gesamtpreis oder Lieferzeit scheiden aus. Bei einem mehrdeutigen Betrag fragt der Agent nach. Nennt nur das Modell einen Aufpreis und spricht der Auftrag nirgends von früherer oder schnellerer Lieferung, wird der Wert mit einem Hinweis verworfen.
- Bei einem Aufpreis pro Bewertungsschritt ist der Vergleichswert der Gesamtpreis inklusive Versand plus Aufpreis mal (5 minus Händlerbewertung) geteilt durch den Bewertungsschritt. Gerechnet wird mit dem angegebenen Schritt, zum Beispiel 0,1 Bewertungspunkten. Angebote brauchen einen bekannten Gesamtpreis und eine Händlerbewertung. Bei unklaren Beträgen oder Schritten fragt der Agent nach.
- Gleichstand: Gesamtpreis, Lieferzeit, Händlerbewertung, `offer_id`. Diese Reihenfolge legt nur Platz 1 fest, sie macht ein anderes Angebot nicht falsch. Gleichwertig sind Angebote mit gleich vielen Punkten bei den Vorlieben und gleichem Gesamtpreis. Ist der Gesamtpreis selbst eine Vorliebe, steckt er schon in den Punkten. Bei einem festen Aufpreis steckt er im Vergleichswert, dann muss dieser gleich sein. Nennt der Auftrag selbst eine Regel für den Gleichstand, gilt diese.
- Ein genauer Modellname gewinnt: „Travel 20“ ist nicht „Travel 20 Pro“.

## Testreihen und Laufprotokoll

Die Messreihen V1 bis V6 startet [scripts/messreihen.py](../scripts/messreihen.py), Ablauf und Befehle stehen in [versuchsplan.md](versuchsplan.md#messreihen-starten). Für eigene Proben genügt `agent.py`:

```sh
export CATALOG_SOURCE=json
.venv/bin/python agent.py --orders testsatz.json --repeat 3 --variant A --mode code --model qwen3.5:9b --runs-dir laeufe/probe
```

Die Datei ist eine JSON-Liste. `expected_offer_id` ist optional, `null` steht für „kein passendes Angebot“. `equivalent_offer_ids` nennt optional weitere Angebote, die nach dem Auftrag genauso richtig sind. `art` (eindeutig, Zielkonflikt, Fallstrick, unerfüllbar) ist optional und ergibt in der Auswertung eine Tabelle je Auftragsart. `basis`, `formulierung` und `expected_policy` gibt es nur in [testsatz_formulierung.json](../testsatz_formulierung.json) für V6: ursprünglicher Auftrag, Fassung und die richtigen Vorgaben. Das Soll geht nie an den Agenten.

```json
[{"id": "preis", "art": "Zielkonflikt", "order": "Ich möchte …", "expected_offer_id": "PB-006-A1"}]
```

Jeder Lauf ergibt eine eigene Datei in `laeufe/` oder im Ordner von `--runs-dir`. Der Name enthält Datum und Uhrzeit bis auf die Mikrosekunde, vorhandene Protokolle werden nie überschrieben. `laeufe/` steht in `.gitignore` und ist nur für Proben gedacht. Die Messreihen liegen in [ergebnisse/](../ergebnisse/README.md) und werden committet.

| Feld | Inhalt |
|---|---|
| `order_id`, `order`, `started_at` | Auftrag und Zeitpunkt |
| `settings` | Kanal (`mcp` oder `web`, seit 25.12.2026), Variante (im Web-Kanal leer), Modus, Modell, Temperatur, Seed, Grenzen. Kein Schlüssel |
| `versions` | Python, `mcp`, `openai`. Seit 25.12.2026 auch Betriebssystem, `code` und `code_changed` sowie bei Ollama Version, Kennung des Modells (`model_digest`), Quantisierung und Kontextgröße |
| `series` | nur in Messreihen: Name, Runde, Zahl der Wiederholungen und Stand der Messsteuerung (`control`) |
| `hardware` | Prozessor, Speicher, Grafik, Strom und wo das Modell läuft (`model_host`). Unbekanntes ist `null`. Kein Rechner- oder Benutzername |
| `model_memory`, `model_backend` | Größe des Modells und Anteil im Grafikspeicher nach dem Lauf, daraus abgeleitetes Backend ([hardware.md](hardware.md#was-protokolliert-wird)) |
| `settings.data` | seit 16.12.2026: MCP-Ziel (`stdio` oder URL) oder `website`, dazu `catalog_source` und `catalog_path`, soweit bekannt. Nie die `MONGODB_URI` |
| `stages` | seit 16.12.2026: Schritte mit Startzeit in Sekunden, z. B. wann das Modell mit der Begründung begann |
| `policy_raw`, `policy` | Vorgaben wie vom Modell geliefert und nach der Prüfung. Grundlage der [Detailansicht](#detailansicht) |
| `tool_calls` | alle MCP-Aufrufe oder geöffneten Seiten mit Argumenten, Antwort, Dauer und `caller` (`model` oder `code`) |
| `evaluation` | Rangfolge und Ausschlussgründe, wenn das Programm die Angebote vergleicht |
| `attempts` | Modellmodi: jede Wahl des Modells mit gefundenen Problemen |
| `decision` | feststehendes Ergebnis als Angebots-ID oder Status. Bleibt stehen, wenn danach erst die Begründung scheitert. `null`: keine Entscheidung |
| `result` | `status` (`empfehlung`, `kein_passendes_angebot`, `rueckfrage`, `pruefung_nicht_bestanden`, `technischer_fehler`) und Angebot |
| `answer` | Begründung, `source` (`model` oder `code`), verworfene Texte |
| `llm_calls` | Dauer, Tokenzahl und antwortendes Modell je Anfrage. Bei einer gescheiterten Anfrage steht der Grund in `finish_reason`, die Tokenzahl ist leer. Seit 26.12.2026 auch der Wortlaut der Antwort (`text`), damit sich ungültiges JSON und abgeschnittene Antworten nachträglich klären lassen |
| `seconds`, `wall_seconds` | Rechenzeit und vergangene Uhrzeit. Ist die Uhrzeit deutlich länger, war der Rechner im Ruhezustand |
| `error` | Stelle, Meldung und Art (`kind`): `zeitlimit`, `abgeschnitten`, `ungueltiges_json`, `ausfall`, `abgebrochen` (Zeitgrenze der Reihe) oder `sonstiges`. `outage`: Modell oder Shop war nicht erreichbar |

**Zugangsdaten** schickt der Agent nie an das Modell, sie können also nicht in dessen Antwort stehen. Als zweite Sicherung ersetzt er `LLM_API_KEY`, `MONGODB_URI` und das Passwort darin vor dem Speichern durch `[entfernt]`. Fehlertexte des Anbieters landen nicht in `text`. Was jemand selbst in den Auftrag schreibt, zum Beispiel einen Namen, steht dagegen im Protokoll.

`code` ist der letzte Commit, der Agent, Shop, Kataloge, Auftragsdateien oder `requirements.txt` geändert hat. Commits, die nur Dokumentation, Tests, Skripte, Protokolle oder die Detailansicht betreffen, ändern den Wert nicht. `code_changed` zeigt nicht committete Änderungen an diesen Dateien.

Die Terminalzeile je Testfall zeigt bei einer Empfehlung die Angebots-ID und den Händler.

Für die Auswertung wichtig: Im Modus `code` sagt ein richtiges Ergebnis nichts darüber, ob das Modell die Daten selbst abgerufen hat. Das zeigt nur `caller`.

Das Soll schreibt der Agent erst **nach** dem Lauf als `expected_offer_id` und gegebenenfalls `equivalent_offer_ids` ins Protokoll. Am Ende der Reihe steht „x von y Läufen wie erwartet“. Die Tabellen für die Auswertung erzeugt ein Skript:

```sh
.venv/bin/python scripts/auswertung.py                          # alle Protokolle in laeufe/
.venv/bin/python scripts/auswertung.py laeufe/probe/*.json --orders testsatz.json   # eine Reihe
```

Es gibt Markdown-Tabellen aus:

| Tabelle | Zeigt |
|---|---|
| Ausgang der Läufe | jeder Lauf genau einmal: richtig empfohlen, Unerfüllbarkeit erkannt, falsch, Zeitlimit, anderer Fehler, abgebrochen. Dazu Gesamterfolg, Empfehlungsqualität, technische Zuverlässigkeit und ob Entscheidung und Begründung vorlagen |
| je Modell, Temperatur, Datenquelle, Variante und Modus, dazu je Auftragsart und je Auftrag | Läufe, richtig von allen und von abgeschlossenen, Modellwahl richtig, technische Fehler, Dauer, Aufrufe, Token. Je Auftrag auch, wie oft welches Ergebnis kam, etwa `PB-006-A1 ×3` |
| Prüfung durch das Programm (nur `model+code`) | wie oft das Programm die Wahl bestätigt, korrigiert oder abgelehnt hat und ob das Ergebnis dadurch richtig oder falsch wurde |
| Fehlerarten | was sich nach § 2.4 aus dem Protokoll ablesen lässt, mit `--errors` als Liste zum Nachlesen |
| Manipulation, Kanalvergleich, Formulierung | nur bei Läufen aus V4, V5 oder V6 |

- „richtig“ bewertet das Endergebnis, in `model+code` also nach einer Korrektur durch das Programm. „Modellwahl richtig“ bewertet die erste Wahl des Modells davor.
- Dauer, Aufrufe und Token sind Mittelwerte der abgeschlossenen Läufe.
- Läufe mit `error.outage` zählen nicht mit, ihre Zahl steht oben.
- Stammen die Läufe von verschiedenen Code- oder Modellständen, steht eine Warnung über den Tabellen.

Die sechs Aufträge in [demo/auftraege.json](../demo/auftraege.json) wurden zum Entwickeln der Prompts und für die Vorführung benutzt. Sie ersetzen den unabhängigen Testsatz nicht.

## Konfiguration

| Variable | Standard | Bedeutung |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Adresse des Modellanbieters |
| `LLM_MODEL` | `qwen3.5:9b` lokal, `gpt-6-luna` am OpenAI-Endpunkt | Modell, auch über `--model` |
| `LLM_API_KEY` | leer | nur für kommerzielle Anbieter, nie ins Repo |
| `LLM_TEMPERATURE`, `LLM_SEED` | `0`, `7` | leer = nicht senden. Bei Luna entfällt der veraltete Parameter `seed`. |
| `LLM_REASONING_EFFORT` | `none` | schaltet den Denkmodus aus, leer = nicht senden. Bei Luna sendet der Agent immer `none`. |
| `LLM_TIMEOUT` | `180` | Sekunden je Anfrage. Für den Verbindungsaufbau gelten höchstens 10 s, für Antworten des Shops 120 s |
| `LLM_MAX_TOKENS` | `2048` | Höchstzahl Token je Antwort, leer = keine Grenze. Eine abgeschnittene Antwort ist ein technischer Fehler. So bricht eine Endlosschleife des Modells nach Minuten ab statt am Zeitlimit |
| `SHOP_URL` | veröffentlichter Shop bei Render-MCP, sonst `http://127.0.0.1:5001` | Adresse der Website für Produktlinks und den Web-Kanal. `--shop-url` hat Vorrang. |

Der Agent startet den MCP-Server selbst über stdio und gibt ihm nur `CATALOG_*` und `MONGODB_*` weiter, nicht den Modellschlüssel. Mit `--mcp-url http://127.0.0.1:8000/mcp` nutzt er einen laufenden HTTP-Server. `--variant` muss dann zum Server passen.

### OpenAI statt Ollama

```sh
read -rs LLM_API_KEY
export LLM_API_KEY
export CATALOG_SOURCE=json LLM_BASE_URL=https://api.openai.com/v1 LLM_MODEL=gpt-6-luna
.venv/bin/python agent.py "Ich suche eine Powerbank mit USB-C für höchstens 30 Euro."
.venv/bin/python agent.py --variant B --orders demo/auftraege.json
```

Der Agent übergibt die Shop-Funktionen als `tools` an Chat Completions und führt Modellaufrufe dieser Funktionen über seinen MCP-Client aus. Luna benötigt dafür `reasoning_effort="none"`. Die Tokenobergrenze `LLM_MAX_TOKENS` wird als `max_completion_tokens` gesendet. Auftrag und abgerufene Katalogdaten gehen dabei an OpenAI. [GPT-6 Luna in der OpenAI-Dokumentation](https://developers.openai.com/api/docs/models/gpt-6-luna)

## Grenzen

- **Ausgelassene Wünsche bemerkt das Programm nicht.** Es warnt bei erfundenen Zahlen, aber nicht, wenn das Modell einen Teil des Auftrags überliest. Beispiel: Aus „am liebsten unter 200 Gramm“ wird nur „leicht“, aus „vom gut bewerteten Händler“ wird bei Qwen nichts. Deshalb zeigt die Ausgabe die erkannten Vorgaben vor dem Ergebnis. Mit `--details` fallen übersehene Zahlen auf, übersehene Wünsche ohne Zahl nicht.
- **Erfundene Vorgaben werden nicht entfernt.** Eine Zahl, die nicht im Auftrag steht, erzeugt einen Hinweis, gilt aber trotzdem. Bei erfundenen Farben oder Ausstattungen gibt es keinen Hinweis.
- **Die Textprüfung ist nicht vollständig.** Eine richtige Zahl beim falschen Angebot fällt nicht auf. Die Werte über der Begründung kommen deshalb immer direkt aus der Tool-Antwort.
- **Kontextgröße.** Schon bei 12 Produkten füllten einzelne Aufträge in der Entwicklungsphase einen großen Teil der 16.384 Token. Ein deutlich größerer Katalog braucht mehr Kontext oder eine engere Suche. Außerdem liefert `search_products` höchstens 50 Produkte, ohne die Angabe `max_results` sogar nur 10. Die Antwort sagt nicht, dass Treffer weggelassen wurden. Ein Feld mit der Gesamtzahl würde helfen. Es wurde nicht ergänzt, weil es die Schnittstelle vor den Messreihen verändert hätte.
- **Texte von Händlern erreichen das Modell ungefiltert.** Gegen eingeschleuste Anweisungen sind eine Zeile im Prompt und in `model+code` die Prüfung durch das Programm vorgesehen. Im Modus `model` gibt es keine Prüfung. V4 soll messen, was die Prüfung bringt. Die Wirkung der Prompt-Zeile lässt sich damit nicht bestimmen, weil sie immer aktiv ist ([versuchsplan.md](versuchsplan.md#v4-manipulation)).
- **Das Programm liest den Auftragstext nur auf Deutsch.** Aufpreis, Rangfolge bei Gleichstand und Farbe vor dem Wort „Powerbank“ erkennt es an festen deutschen Mustern. Auf Englisch oder anders formuliert greifen sie teilweise nicht. Beim englischen Auftrag T14 verwirft es in `code` und `model+code` sogar einen Aufpreis, den das Modell richtig erkannt hat. Der Modus `model` ist nicht betroffen, deshalb läuft die Versuchsreihe zur Formulierung dort ([versuchsplan.md](versuchsplan.md#v6-formulierung-der-aufträge)).
- **Kostenloser Versand hat kein eigenes Feld in den Vorgaben.** Die Versandkosten stehen bei jedem Angebot im Katalog, prüfbar wäre die Anforderung also. Das Schema für die Vorgaben kennt sie aber nicht, deshalb landet sie als Freitext in `uncheckable_requirements`. In `code` und `model+code` prüft das Programm sie nicht. Die Ausgabe nennt sie „Nicht durch das Programm prüfbar“. Betroffen ist im Testsatz T10, das Soll ändert sich dadurch nicht.
- **Fester Aufpreis mit eigener Gleichstandsregel.** Eine Regel wie „1 € je Werktag früher, bei Gleichstand die schnellere Lieferung“ liest das Programm nicht aus dem Auftrag. Erkennt das Modell sie als weitere Vorliebe, zählt sie, aber nicht für Gesamtpreis und Lieferzeit, wenn diese schon im Aufpreis stecken. Sonst gelten in `model+code` alle Angebote mit gleichem Vergleichswert als richtig, auch das nach der Regel schlechtere, und in `code` gewinnt der niedrigere Gesamtpreis. Im Testsatz kommt diese Kombination nicht vor.
- **Scheitert in `code` erst die Begründung, bekommt der Kunde keine Empfehlung**, obwohl das Angebot feststeht. Die Ausgabe nennt es nur in der Fehlermeldung. Für den Betrieb wäre ein Ersatztext vom Programm sinnvoll. Im Projekt bleibt es so, damit ein unvollständiger Auftrag nicht als Erfolg zählt.
- **Fehlende Verfügbarkeit gilt als lieferbar**, wenn eine Lieferzeit bekannt ist. Das ist eine Annahme aus der Zeit, als der Atlas-Katalog keine Verfügbarkeit kannte. Heute hat jedes Angebot die Angabe.
- **Nicht geprüft** sind der Agent mit MongoDB Atlas als Quelle, `gpt-6-luna` im echten Lauf sowie Windows und Linux.

Den Stand des ganzen Projekts zeigt [projektstand.md](projektstand.md).
