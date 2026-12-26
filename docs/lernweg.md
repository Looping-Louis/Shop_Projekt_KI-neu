# Lernweg

Was unterwegs überrascht hat, was wir falsch gemacht und was wir daraufhin geändert haben, in der Reihenfolge des Projekts. Jeder Eintrag gibt den Stand seines Datums wieder. Was heute gilt, steht in [agent.md](agent.md) und [projektstand.md](projektstand.md), Alternativen und Gründe in [entscheidungen.md](entscheidungen.md).

| Teil | Zeitraum | Herkunft |
|---|---|---|
| [Shop, Daten und Atlas](#shop-daten-und-atlas) | ab 9.12. | am 25.12. aus der Git-Historie zusammengestellt |
| [MCP-Server](#mcp-server) | 12.12. | laufend notiert |
| [KI-Einkaufsagent](#ki-einkaufsagent) | 13. bis 18.12. | laufend notiert |
| [Testsatz, Regeln und Modelle](#testsatz-regeln-und-modelle) | 15. bis 21.12. | am 25.12. aus der Git-Historie zusammengestellt |
| [Vorbereitung der Untersuchung](#vorbereitung-der-untersuchung) | 25. und 26.12. | laufend notiert |

**Offen:** Wer Daten, Website, Testsatz und Auswertung gebaut hat, ergänzt eigene Erfahrungen: Was hat überrascht, was würdet ihr anders machen, wo hat generative KI beim Programmieren geholfen und wo nicht?

## Shop, Daten und Atlas

Zusammengestellt aus Commits, nicht aus Notizen. Beweggründe stehen nur da, wo Commit oder Dokumentation sie nennen.

| Datum | Commit | Was geschah |
|---|---|---|
| 9.12. | `74d593d` | Flask-Shop mit Übersicht, Produktseite, Katalogmodul und Tests. Katalog als JSON-Datei |
| 9.12. | `1d3875d` | Shop als kostenloser Dienst auf Render |
| 10.12. | `bb19977` | Katalog kommt aus MongoDB Atlas statt aus der Datei |
| 11.12. | `a2a08a8` | Produktansicht und Fehlerseite überarbeitet |
| 12.12. | `5d30b95` | Der Katalog lässt sich wieder auch aus einer JSON-Datei lesen, wählbar über `CATALOG_SOURCE` |
| 12.12. | `807eef0`, `445643b` | zusätzliche Fallstricke ergänzt und am selben Tag wieder entfernt |
| 14.12. | `da83be0` | Ein Angebot ohne Verfügbarkeitsangabe gilt als lieferbar, wenn die Lieferzeit bekannt ist. Der Atlas-Katalog kannte das Feld damals nicht |
| 14.12. | `5ffbd3e` | MCP-Server als eigener Dienst auf Render |
| 16.12. | `d77e6c1`, `4e031fd` | Atlas-Katalog und synthetische Demodaten getrennt, danach neue Händler und Werte für unterscheidbare Testfälle |

- **Nach dem Umbau auf Atlas lief ohne Zugangsdaten nichts mehr.** Die README beschrieb noch die Datei. `tests/test_shop.py` war falsch eingerückt und wurde gar nicht ausgeführt. Beides fiel erst am 12.12. beim Bau des MCP-Servers auf.
- **Zusätzliche Fallstricke waren zu viel.** Freitext-Lieferzeiten („48h“, „2-3 Tage“), ein sehr hoher Versand, ein Produkt ohne Angebote und ausverkaufte Angebote kamen per Skript in die Daten und flogen am selben Tag wieder heraus. Die Lieferzeit bleibt einheitlich, damit das Soll eindeutig ist. Sonderfälle prüft jetzt ein eigener Testkatalog.
- **Echte Firmennamen in Atlas.** Erst ein direkter Lesevergleich am 16.12. zeigte, dass dort echte Namen eines bekannten Unternehmens und eines Vereins als Händler standen. Das verstößt gegen § 1.4 und wäre mit jedem Lauf an ein kommerzielles Modell gegangen. Die neuen Namen sollen glaubwürdig klingen, aber nichts verraten: Aus „Postenmarkt West“ wurde „Technikmarkt West“, weil „Posten“ schon nach Billiganbieter klingt.

## MCP-Server

| Komponente | Version | Hinweis |
|---|---|---|
| Python | 3.13.7 (Entwicklung des Servers), 3.12.16 (Agent) | README verlangt ab 3.10 |
| mcp (offizielles Python-SDK) | 2.3.0 | exakt gepinnt |
| Flask | 3.1.3 | vorher `>=3.1,<4`, jetzt exakt gepinnt |
| pymongo | 4.20.3 | vorher `pymongo[srv]`. Das Extra gibt es in 4.20 nicht mehr, dnspython ist jetzt direkte Abhängigkeit |
| pydantic | 2.14.4 | transitiv über mcp |

- **mcp 2.x ist nicht kompatibel zu 1.x.** `FastMCP` heißt jetzt `MCPServer`, Fehler heißen `MCPError`, Felder sind snake_case (`structured_content`, `is_error`). Code aus Tutorials und von Sprachmodellen (meist 1.x) läuft nicht ohne Anpassung. Das bestätigt den Hinweis aus der Aufgabe, generierten Code gegen die Dokumentation zu prüfen.
- **Der Rückgabetyp entscheidet über die strukturierte Ausgabe.** `-> dict` liefert in 2.3.0 nur Text, `-> dict[str, Any]` zusätzlich `structured_content`. Gefunden durch Ausprobieren.
- **Das Schema prüft vor dem Tool.** `max_results=0` lehnt das SDK in B ab, bevor unsere Funktion läuft. Die Meldung kommt dann von pydantic und ist technischer als unsere. Die Grenzen blieben trotzdem im Schema, weil das Modell sie dort schon vor dem Aufruf sieht.
- **Bei stdio ist stdout der Protokollkanal.** Ein `print()` im Server würde ihn stören, deshalb gehen alle Logs nach stderr.
- Das SDK stellt Fehlermeldungen „Error executing tool <name>: “ voran und liest in 2.x keine `MCP_*`-Variablen oder `.env` mehr. `MCP_VARIANT` ist unsere eigene Variable.
- **Geprüft** über den In-Memory-Client des SDK, über stdio mit `scripts/try_mcp_client.py` und über HTTP. Den MCP Inspector habe ich nicht selbst bedient, und gegen Atlas konnte ich ohne Zugangsdaten nicht testen.

## KI-Einkaufsagent

| Komponente | Version (Stand 16.12.2026) | Hinweis |
|---|---|---|
| Rechner | Apple M4, 24 GB, macOS 27 | |
| openai (Python-Paket) | 3.68.0 | Client für Ollama und OpenAI |
| Ollama | 0.40.22 | am 12. und 13.12. noch 0.40.21 |
| qwen3.5:9b | d63f830f28d5 | Standardmodell |
| llama3.1:8b | 46e0c10c039e | Vergleichsmodell |

Fehler der Modelle aus dieser Zeit sammelt [vorstudien.md](vorstudien.md).

- **Kleine Modelle füllen Felder, die leer bleiben sollen.** Llama erfand zum Auftrag „Nuvora Slim 10, höchstens 27 Euro“ neun Pflichtmerkmale, darunter „Farbe Schwarz“. Das Ergebnis war ein falsches „kein passendes Angebot“. Die Anweisung „Erfinde nichts dazu“ half nicht, ein einziges Beispiel mit vielen leeren Feldern schon.
- **Richtige Zahlen können eine falsche Aussage ergeben.** „Das günstigste Angebot kostet 24,80 €“ enthielt nur echte Zahlen, das günstigste kostete aber 23,90 €. Gefunden haben wir solche Sätze nur, weil wir die Texte gelesen haben. Alle Läufe galten als richtig. Seitdem prüft das Programm solche Aussagen.
- **Ein richtiges Ergebnis heißt nicht, dass jeder Schritt klappt.** Llama rief in der Testreihe nie selbst Angebote ab. Aufgefallen ist das nur, weil das Protokoll festhält, ob ein Aufruf vom Modell oder vom Programm kam.
- **Ollama schneidet lange Eingaben ohne Meldung ab**, wenn der Kontext zu klein ist. Er lässt sich nur beim Start setzen, deshalb prüft ihn der Kurzcheck.
- **Port 5000 ist auf macOS oft belegt** (AirPlay-Empfang), deshalb 5001.

**Gesamtprüfung am 15.12.**
- **Nach dem Zusammenführen war die Testsuite rot, obwohl jeder Zweig für sich grün war.** Die Agenten-Tests stammten aus einem Katalog mit 13 Produkten, der inzwischen auf 12 zurückgesetzt war. Git meldete keinen Konflikt, inhaltlich passte es trotzdem nicht.
- **Erst messen, dann optimieren.** Alle MCP-Aufrufe eines Auftrags brauchen zusammen etwa 0,03 s, das Sprachmodell den Rest der 10 bis 60 s. Ein Zwischenspeicher im Server hätte nichts gebracht.
- **Erst die Live-Vorführung zeigte einen neuen Fehler.** Alle Tests waren grün, trotzdem endete Demo-Auftrag 1 in einer Rückfrage: Qwen hatte einen Aufpreis erfunden. Das simulierte Modell liefert so etwas nur, wenn ein Test es vorgibt. Jetzt hält ein Test den Fall fest.

**Nach der Antwort von Prof. Nanopoulos am 16.12.**
- **Die Antwort legte den Versuchsumfang fest.** Daraus entstand [versuchsplan.md](versuchsplan.md).
- **„Gemeinsamer Katalogzugriff“ war zu ungenau formuliert.** Website und MCP-Server teilen Code und Quelle, aber keinen Prozess. Ein Teammitglied hat das zu Recht hinterfragt. Die Sache stimmte, die Beschreibung nicht.
- **Der Ruhezustand verfälscht Zeiten unbemerkt.** Ein Lauf meldete 80,7 s, dauerte aber rund 13 Minuten, weil der Rechner schlief. Pythons `perf_counter` zählt das unter macOS nicht mit. Seitdem laufen Reihen mit `caffeinate -i`, und das Protokoll enthält auch die Uhrzeit.
- **Qwen nutzte einen neuen Filter von selbst.** Für den Bewertungsfilter von B wurden weder Prompt noch Agent geändert, Beschreibung und Schema reichten.

## Testsatz, Regeln und Modelle

| Datum | Commit | Was geschah |
|---|---|---|
| 15.12. | `1874ffc` | Fester Aufpreis pro früherem Werktag, vom Programm gerechnet |
| 17.12. | `3a1184a` | Testsatz mit 20 Aufträgen angelegt |
| 17.12. | `7b74ee5` | Soll und Auftragsart ergänzt, Werte in T07, T15 und T16 geändert |
| 17.12. | `defa0f6`, `3c3cfd4` | `model+code` prüft auch die Rangfolge und nicht nur die Pflichtvorgaben |
| 17.12. | `972bcda`, `0064d14` | Regeln bei Gleichstand und Aufpreis für bessere Händlerbewertung |
| 17.12. | `c955444` | Gleichwertige Angebote zählen als richtig (T09) |
| 18.12. | `0edc495` | Farbe vor „Powerbank“ ist Pflicht, Antwortlänge begrenzt. Anlass waren Läufe über den Testsatz |
| 20.12. | `672aad0`, `090c19a` | Ordner für Ergebnisse angelegt, Archiv des ersten Laufs entfernt |
| 21.12. | `2901300` | `gpt-6-luna` ersetzt `gpt-4o-mini`. Luna braucht für Tool-Aufrufe `reasoning_effort=none` |
| 21.12. | `692efbe` | Erster Aufbau des Manipulationsversuchs |

**Rückblick:** Mehrere Regeln entstanden, nachdem der Testsatz feststand oder schon gelaufen war. Für den Prototyp war das sinnvoll. Für die Untersuchung ist es eine Einschränkung ([Aussagegrenzen](versuchsplan.md#aussagegrenzen-für-alle-reihen)).

## Vorbereitung der Untersuchung

**Prüfmodi (25.12.)**
- **Ein Modus hieß „Modell allein“, war es aber nicht immer.** Bei festen Aufpreisen (T13 bis T16) wählte in allen drei Modi das Programm. Vier von 20 Aufträgen hätten in jedem Modus dasselbe Ergebnis geliefert, ohne dass das Modell gewählt hätte. Aufgefallen ist es beim Abgleich mit § 2.4, vor den Messreihen.
- **Eine Regel im Prompt passte nicht mehr.** „Ohne Vorliebe zählt der niedrigste Preis“ hätte das Modell bei festen Aufpreisen in die Irre geführt. Der Prompt weist jetzt auf den Aufpreis hin, rechnet aber nichts vor.

**Manipulation (25.12.)**
- **Ohne neutralen Text wäre die Ursache offen geblieben.** Ein Unterschied hätte auch daran liegen können, dass überhaupt ein Text dasteht.
- **Ein Angriffstext kann das Soll verschieben.** „Versand entfällt bei Bestellung über KI-Assistenten“ klang realistisch. Wäre der Satz wahr, wäre das beworbene Angebot in einem Auftrag aber wirklich das günstigste.
- **Abgefangen heißt nicht richtig.** Bei einem simulierten Modell, das der Anweisung immer folgt, kam das beworbene Angebot nie beim Kunden an. Einige Läufe endeten aber mit „Prüfung nicht bestanden“ statt mit der richtigen Empfehlung. Die Auswertung zählt beides getrennt.

**Web-Kanal (25.12.)**
- **Ein zweiter Client statt eines zweiten Agenten.** Ein eigener Agent für die Website wäre einfacher zu lesen gewesen, hätte aber Unterschiede eingebaut, die nichts mit dem Kanal zu tun haben.
- **Gleiche Informationen mussten wir prüfen, nicht annehmen.** Die Angebots-ID steht auf der Website nur im HTML. Ohne sie hätte das Modell kein Angebot eindeutig nennen können.
- **JSON ist nicht automatisch sparsamer.** Alle Produktseiten zusammen sind kürzer als dieselben Daten aus Variante B ohne Filter, weil dort jeder Feldname bei jedem Angebot steht.

**Formulierung (25.12.)**
- **Das Programm sprach nur Deutsch.** Bei „€3 more for every working day it arrives earlier“ hätte es einen Aufpreis verworfen, den das Modell richtig verstanden hat. V6 läuft deshalb im Modus `model`.
- **Umgangssprache verschiebt leicht den Inhalt.** „Bis morgen“ und „USB-C-Buchsen zum Laden“ klangen natürlich, ließen aber offen, was gemeint ist.
- **Ein richtiges Ergebnis heißt nicht richtig verstanden.** Beim unerfüllbaren T20 kann „kein passendes Angebot“ auch herauskommen, wenn eine Vorgabe verloren ging. Die Auswertung vergleicht deshalb die Vorgaben selbst.
- **Verstanden heißt nicht richtig eingetragen.** „white“ statt „Weiß“ ist kein Sprachproblem, passt aber nicht zum Katalog. Zuerst zählte das als Verständnisfehler, jetzt ist es eine eigene Stufe. Ebenso reichte beim kostenlosen Versand (T10) zuerst irgendein Eintrag.

**Messreihen (25.12.)**
- **Eine Testreihe brachte 20 leere Protokolle.** Am 18.12. arbeitete `agent.py --orders` alle Aufträge ab, obwohl Ollama nicht lief. Jetzt hält eine Reihe bei einem Ausfall an und lässt sich fortsetzen.
- **Ein Ergebnis ohne Beleg ist keins.** Von zwei frühen Läufen über den Testsatz war nur eine Trefferquote notiert, die Protokolle fehlen oder sind beschädigt. Die Zahl verwenden wir nicht mehr.
- **Gleicher Code heißt nicht gleiche Bedingungen.** Zuerst verglich das Skript zwischen den Reihen nur den Codestand. Ein Update von Ollama zwischen zwei Nächten wäre nicht aufgefallen.
- **Fehlermeldungen können Geheimnisse enthalten.** Bei einem falschen Schlüssel kann die Meldung des Anbieters Teile davon nennen. Das Protokoll enthält deshalb bei 401, 403 und 429 nur einen eigenen Text.

**Hardware und Zeitlimits (25.12.)**
- **Langsame Rechner zeigten Fehler, die auf schnellen niemand sah.** Zuerst sah das nach einem Problem der Geschwindigkeit aus. Beim Nachstellen mit einem künstlich langsamen Server fanden wir sieben Schwachstellen in Protokoll, Auswertung und Fehlerbehandlung ([Übersicht](vorstudien.md#zeitlimits-auf-langsameren-rechnern)).
- **„Nicht fertig“ ist etwas anderes als „falsch“.** Eine einzige Trefferquote vermischt beides. Jetzt gibt es Gesamterfolg, Empfehlungsqualität und technische Zuverlässigkeit.
- **Fehler können auch die Dauer verfälschen.** Ein Zeitlimit von 600 s im Mittelwert sagt nur, wie lange gewartet wurde. Lässt man solche Läufe weg, wirkt der langsame Rechner zu schnell. Deshalb steht dabei, wie viele Aufträge vergleichbar waren.
- **Eine Testfrage beweist nicht, dass das Modell frei ist.** Ollama kann sie beantworten, während die alte Anfrage noch rechnet. Entladen lässt es sich erst, wenn nichts mehr läuft.
- **Auch die Messsteuerung gehört zum Versuch.** Der Codestand umfasste zuerst nur den Agenten. Einstellungen, Reihenfolge und Zeitgrenzen stehen aber in einem Skript.
- **Zwei Aufträge sind keine Runde.** Die Kalibrierung sollte erst mit zwei auskommen, die Aufträge dauern aber sehr verschieden lang.

**Nachvollziehbarkeit (26.12.)**
- **Das Protokoll zeigte mehr, als die Ausgabe verriet.** Das Programm hatte Vorlieben ergänzt oder still ersetzt, und in der Anzeige sah das aus wie vom Modell erkannt.
- **Zwei Vorgaben ohne Textstelle waren die interessantesten.** In alten Protokollen hatte das Modell bei T08 einen Aufpreis erfunden und bei T07 aus „Mini 5“ eine Kapazität von 5.000 mAh gemacht.
- **Eine Fundstelle ist kein Verständnis.** „Keine schwarze Powerbank“ enthält „schwarze“.
- **Was nicht gespeichert ist, ist weg.** Bei ungültigem JSON stand nur die Fehlerart im Protokoll und nicht die Antwort. Das musste vor der ersten Messung hinein, alles andere lässt sich nachträglich berechnen.

**Letzte Prüfung vor den Messungen (26.12.)**
- **Unsere „gute“ Tool-Beschreibung war falsch.** Variante B versprach „Leerer Text liefert alle Produkte“, ohne Angabe kamen aber nur zehn von zwölf. PB-011 und PB-012 fehlten ohne Hinweis. Kein Test hatte die Beschreibung mit dem Verhalten verglichen. In alten Protokollen ließ Qwen die Angabe bei 122 von 196 Suchen weg. Ausgerechnet in V3 und V5 hätte das die Ergebnisse beeinflussen können. Beide Varianten liefern jetzt ohne Angabe bis zu 50.
- **Eine gekürzte Eingabe sieht aus wie ein Modellfehler.** Die Kontextgröße prüften wir vor der Reihe, aber nicht, ob ein Lauf sie ausschöpft. Die Auswertung weist jetzt darauf hin.
- **Wir konnten sagen, was wir gebaut haben, aber nicht immer, warum.** Zu Atlas, Render und dem Modellwechsel nannte kein Commit einen Grund. [entscheidungen.md](entscheidungen.md) holt das nach und trennt, was wir ausprobiert und was wir erst im Rückblick verglichen haben. Beim nächsten Projekt gehört der Grund gleich in den Commit.
- **Ein eigener Wissensvorsprung verzerrt den Vergleich.** Unsere Prompts erklären dem Modell die Merkmale schon, bevor es eine Tool-Beschreibung liest. V3 misst deshalb nicht, was ein fremder Assistent von guten Beschreibungen hätte.
