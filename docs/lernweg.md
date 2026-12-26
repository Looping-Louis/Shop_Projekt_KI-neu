# Lernweg

Kurze Einträge zu Entscheidungen, Alternativen und Überraschungen, in der Reihenfolge des Projekts. Jeder Eintrag gibt den Stand seines Datums wieder. Was heute gilt, steht in [agent.md](agent.md) und [projektstand.md](projektstand.md).

| Teil | Zeitraum | Herkunft |
|---|---|---|
| [Shop, Daten und Atlas](#shop-daten-und-atlas) | ab 9.12. | am 25.12. aus der Git-Historie zusammengestellt |
| [MCP-Server](#mcp-server) | 12.12. | laufend notiert |
| [KI-Einkaufsagent](#ki-einkaufsagent) | 13. bis 25.12. | laufend notiert |
| [Testsatz, Regeln und Modelle](#testsatz-regeln-und-modelle) | 17. bis 21.12. | am 25.12. aus der Git-Historie zusammengestellt |

# Shop, Daten und Atlas

Zusammengestellt aus Commits und Änderungen, nicht aus Notizen. Beweggründe stehen nur da, wo Commit oder Dokumentation sie nennen. **Ergänzen sollten die Beteiligten:** Welche Alternativen gab es, was hat überrascht?

| Datum | Commit | Was geschah |
|---|---|---|
| 9.12. | `74d593d` | Flask-Shop mit Übersicht, Produktseite, Katalogmodul und Tests. Katalog als JSON-Datei |
| 9.12. | `1d3875d` | Shop als kostenloser Dienst auf Render |
| 10.12. | `bb19977` | Katalog kommt aus MongoDB Atlas statt aus der Datei |
| 11.12. | `a2a08a8` | Produktansicht und Fehlerseite überarbeitet |
| 12.12. | `5d30b95` | Der Katalog lässt sich wieder auch aus einer JSON-Datei lesen, wählbar über `CATALOG_SOURCE` |
| 12.12. | `807eef0`, `445643b` | zusätzliche Fallstricke ergänzt und am selben Tag wieder entfernt, Gründe unter [Entscheidungen](#entscheidungen) |
| 14.12. | `da83be0` | Ein Angebot ohne Verfügbarkeitsangabe gilt als lieferbar, wenn die Lieferzeit bekannt ist. Der Atlas-Katalog kannte das Feld damals nicht |
| 14.12. | `5ffbd3e` | MCP-Server als eigener Dienst auf Render |
| 16.12. | `d77e6c1`, `4e031fd` | Atlas-Katalog und synthetische Demodaten getrennt, danach neue Händler und Werte für unterscheidbare Testfälle |

# MCP-Server

Stand: 12.12.2026.

## Verwendete Versionen

| Komponente | Version | Hinweis |
|---|---|---|
| Python | 3.13.7 (auf dem Rechner, auf dem der Server entstand) | README verlangt ab 3.10. Der Agent wurde mit 3.12.16 entwickelt |
| mcp (offizielles Python-SDK) | 2.3.0 | exakt gepinnt in `requirements.txt` |
| Flask | 3.1.3 | vorher `>=3.1,<4`, jetzt exakt gepinnt |
| pymongo | 4.20.3 | vorher `pymongo[srv]`; das Extra gibt es in 4.20 nicht mehr, dnspython ist jetzt direkte Abhängigkeit |
| pydantic | 2.14.4 | transitiv über mcp |

## Ausgangslage im Repo

- Flask-Shop mit `catalog.py` als gemeinsamer Datenschicht. Das Modul war schon dafür gedacht, dass der „spätere MCP-Server“ `load_catalog()` importiert.
- Seit dem letzten Merge las `catalog.py` **nur noch aus MongoDB Atlas**. Ohne `MONGODB_URI` lief nichts, die README beschrieb aber noch die JSON-Datei.
- Der damalige lokale Demokatalog enthielt 12 synthetische Powerbanks mit je 2–4 Angeboten. Ein Feld für die Verfügbarkeit fehlte.
- `tests/test_shop.py` war nach dem Mongo-Umbau falsch eingerückt und lief gar nicht. Ich habe das in einem eigenen Commit repariert, ohne Inhalt zu ändern.

## Entscheidungen

**Sprache und Struktur.** Ich bleibe bei Python, flachen Modulen im Wurzelverzeichnis und `unittest`, weil das Repo diese Konventionen schon nutzt. pytest kann die Tests trotzdem ausführen. Tool-Beschreibungen sind auf Deutsch wie der Rest des Repos und die Daten („Schwarz“, „Werktage“). Feldnamen sind englisch, mit Einheit im Namen (`price_eur`, `weight_g`).

**Eine Datenquelle.** Alternativen: (a) MCP-Server liest nur Mongo. Dann ist ohne Zugangsdaten weder Entwicklung noch ein Test möglich. (b) MCP-Server liest eine eigene JSON-Datei. Dann gibt es zwei Quellen, und Widersprüche sind möglich. Gewählt: `catalog.py` bleibt die eine Datenschicht für Website und Server. `CATALOG_SOURCE=mongodb|json` wählt nur, woher sie liest. Standard ist `mongodb`, damit sich für Render und die bestehenden Tests nichts ändert. Die Quelle wird explizit gesetzt und nicht automatisch erkannt, damit nicht unbemerkt aus der falschen Quelle gelesen wird. Der Server schreibt die gewählte Quelle beim Start ins Log.

**Datenmodell.**
- Die Lieferzeit bleibt wie im Teamstand eine ganze Zahl an Werktagen (`delivery_workdays`). Die Tools geben sie als `delivery_days_min`/`delivery_days_max` aus, weil `catalog.py` intern schon mit einer Spanne arbeitet (das ältere Format `delivery_days: [2, 4]` wird weiter gelesen).
- `availability` ist `in_stock` oder `out_of_stock`, als String statt Boolean, damit es in der Tool-Ausgabe selbsterklärend ist. Das ist die einzige Ergänzung an den Daten. Alle Angebote sind `in_stock`.
- Der **Gesamtpreis wird nicht gespeichert**. `catalog.py` berechnet ihn bei Bedarf, und nur Variante B gibt ihn aus. Stünde er in den Rohdaten, wäre „A ohne Gesamtpreis“ nur noch eine Frage des Ausblendens. Außerdem könnte er von Preis und Versand abweichen.
- Beträge liegen in den Rohdaten als Cent-Ganzzahlen vor (bestehende Konvention, keine Rundungsfehler). Die Tools geben Euro mit zwei Nachkommastellen aus, weil Sprachmodelle damit natürlicher umgehen.
- Die Website zeigt jetzt auch die Verfügbarkeit, und „ab … inkl. Versand“ zählt nur lieferbare Angebote. Sonst würden Website und MCP-Server sich widersprechen.

**Keine zusätzlichen Fallstricke (Entscheidung 12.12.2026).** Zuerst hatte ich per Skript mit festem Seed weitere Fallstricke in die Daten eingebaut: Lieferzeit als uneinheitlicher Freitext („48h“, „2-3 Tage“), ein Angebot mit sehr hohem Versand, ein Produkt ohne Angebote und ausverkaufte Angebote. Das haben wir wieder entfernt. Die Daten bleiben beim Teamstand, und die Lieferzeit wird nicht als Freitext behandelt. Folgen:
- Die Originaldaten enthalten weiterhin zwei Arten von Stolperstellen, nämlich „niedrigster Artikelpreis ≠ günstigster Gesamtpreis“ bei 9 von 12 Produkten und ähnlich klingende Modelle. Das war der Stand vom 12.12. Seit dem neuen Katalog vom 16.12. sind es 7 von 12 Produkten und vier Arten ([fallstricke.md](fallstricke.md)).
- Der Variantenunterschied „Lieferzeit als Freitext vs. einheitlich in Tagen“ entfällt. A und B unterscheiden sich jetzt in vier statt fünf Punkten, die Lieferzeit ist in beiden gleich.
- Server und Website können ausverkaufte Angebote und Produkte ohne Angebote trotzdem verarbeiten. Getestet wird das mit einem kleinen synthetischen Testkatalog, nicht mit den echten Daten.

**Tool-Zuschnitt (3 Tools).** `search_products` → `get_product_details` → `get_offers` entspricht dem natürlichen Ablauf „finden → verstehen → vergleichen“. Jedes Tool beantwortet genau eine Frage.
- `category`-Parameter weggelassen: Es gibt nur eine Kategorie, der Parameter wäre nur Rauschen. Die Kategorie steht in den Produktdetails.
- `compare_offers` weggelassen: Es liefert keine Information, die `get_offers` nicht schon hat. Bei Bedarf ruft der Agent `get_offers` mehrmals auf. Weniger Tools bedeutet auch weniger Unterschiede, die man auswerten muss.
- Die Suche ist bewusst einfach: Jedes Suchwort, das im Text vorkommt, gibt einen Punkt (Oder-Suche mit Ranking). Eine Und-Suche hätte bei natürlichsprachigen Anfragen zu oft 0 Treffer geliefert. Nachteil: Bei kurzen Zahlen wie „10“ kommen viele schwache Treffer mit.

**Variantenunterschiede.** Details und Hypothesen in [mcp_varianten.md](mcp_varianten.md). Kernentscheidung: In beiden Varianten dieselben Tool-Namen und derselbe Zuschnitt, abweichend von „A: wenige/grobe Tools“. Begründung: Sonst käme ein weiterer Unterschied hinzu, und man könnte noch schlechter sagen, woran ein Unterschied liegt. Variante A sortiert Angebote nach `offer_id` und nicht nach Gesamtpreis, weil schon die Sortierung eine vorberechnete Hilfe wäre. Die Varianten sind zwei kleine Registrierungsfunktionen über derselben Fachlogik und kein Code-Duplikat. So sieht man die Unterschiede in [mcp_server.py](../mcp_server.py) direkt nebeneinander.

**Fehlerbehandlung.** Fachliche Fehler (unbekannte ID, ungültiger Wert) werfen in `mcp_tools.py` einen `ShopToolError`. Der Server macht daraus je nach Variante eine knappe oder eine ausführliche `ToolError`-Meldung. Das SDK schickt sie als normales Tool-Ergebnis mit `is_error=True`, ohne Stacktrace. Technische Fehler (Katalog nicht ladbar) ergeben in beiden Varianten dieselbe Meldung, die Details landen im Server-Log auf stderr.

**Transport.** Standard ist stdio: Der Agent startet den Server als Unterprozess, ohne Port, Netzwerk oder Authentifizierung. Zusätzlich gibt es `--transport http` (Streamable HTTP unter `/mcp`) für den Fall, dass der Agent in einem anderen Prozess oder auf einem anderen Rechner läuft. Das kostet nur eine Zeile, weil das SDK beides mitbringt. SSE habe ich nicht angeboten, laut SDK-Doku ist es abgelöst.

**Nur lesend.** Kein Tool schreibt. Die Tools tragen `read_only_hint=True` als Annotation, und ein Test prüft, dass die Katalogdatei nach Tool-Aufrufen unverändert ist.

## Unerwartetes

- **mcp 2.x ist nicht mehr API-kompatibel zu 1.x.** `FastMCP` heißt jetzt `MCPServer` (`from mcp.server import MCPServer`). Der alte Import `mcp.server.fastmcp` bricht absichtlich mit einem Hinweis auf den Migrationsleitfaden ab. Fehler heißen `MCPError` statt `McpError`, Felder sind snake_case (`structured_content`, `is_error`, `read_only_hint`). Code aus Tutorials und von Sprachmodellen (meist 1.x) läuft also nicht ohne Anpassung. Das bestätigt den Hinweis aus der Aufgabe, generierten Code gegen die Doku zu prüfen.
- **Rückgabetyp entscheidet über strukturierte Ausgabe.** `-> dict` liefert in 2.3.0 nur Text, `-> dict[str, Any]` liefert zusätzlich `structured_content`. Mit `structured_output=True` bricht `-> dict` sogar beim Registrieren ab. Gefunden durch Ausprobieren mit dem In-Memory-Client.
- **Schema-Validierung vor dem Tool.** Werte außerhalb der im Schema angegebenen Grenzen (z. B. `max_results=0` in B) lehnt das SDK ab, bevor unsere Funktion läuft. Die Meldung kommt dann von pydantic („Input should be greater than or equal to 1“) und nicht aus unserem Text. Sie ist lesbar, aber technischer. Ich habe die Grenzen trotzdem im Schema gelassen, weil das Modell sie dort schon vor dem Aufruf sieht.
- Das SDK stellt jeder Fehlermeldung „Error executing tool <name>: “ voran.
- Das SDK liest in 2.x keine `MCP_*`-Umgebungsvariablen und keine `.env` mehr. `MCP_VARIANT` ist deshalb ausschließlich unsere eigene Variable.
- Bei stdio ist stdout der Protokollkanal. Ein `print()` im Server würde das Protokoll stören, deshalb gehen alle Logs nach stderr.

## Wie geprüft

- 40 Tests (`python -m unittest discover -s tests`): bestehende Shop-Tests sowie beide Varianten über den echten In-Memory-Client des SDK (Treffer, keine Treffer, unbekannte ID, Gesamtpreis, Filter, Hinweise, ausverkauft und ohne Angebote mit synthetischem Testkatalog, nur lesend, Datenanforderungen).
- Manuell über stdio als Unterprozess mit `scripts/try_mcp_client.py` (beide Varianten) und über `--transport http` mit einem URL-Client.
- Den MCP Inspector habe ich nicht selbst bedient (er braucht Node/npx und eine Browser-Oberfläche). Der Aufruf steht in der README.
- MongoDB als Quelle konnte ich nicht gegen Atlas testen, weil ich keine Zugangsdaten habe. Der Mongo-Pfad ist unverändert und durch die bestehenden Shop-Tests (Fake-Collection) abgedeckt.

# KI-Einkaufsagent

Entscheidungen stehen ausführlich in [agent.md](agent.md), Erfahrungen mit echten Modellen in [vorstudien.md](vorstudien.md). Hier nur, was unterwegs überrascht hat.

## Verwendete Versionen

| Komponente | Version (Stand 16.12.2026) | Hinweis |
|---|---|---|
| Python | 3.12.16 | macOS 27, Apple M4, 24 GB |
| mcp | 2.3.0 | Client aus demselben SDK wie der Server |
| openai (Python-Paket) | 3.68.0 | nur als Client für die OpenAI-kompatible Schnittstelle von Ollama |
| Ollama | 0.40.22 | über Homebrew, Messungen vom 12. und 13.12. mit 0.40.21 |
| qwen3.5:9b | d63f830f28d5 | Standardmodell |
| llama3.1:8b | 46e0c10c039e | Vergleichsmodell |

## Unerwartetes

- **Kleine Modelle füllen Felder, die leer bleiben sollen.** Llama erfand zum Auftrag „Nuvora Slim 10, höchstens 27 Euro“ neun Pflichtmerkmale, darunter „Farbe Schwarz“ und „Gewicht 200 g“. Das Ergebnis war ein falsches „kein passendes Angebot“. Die Anweisung „Erfinde nichts dazu“ half nicht, ein einziges Beispiel mit vielen leeren Feldern schon.
- **Richtige Zahlen können eine falsche Aussage ergeben.** „Das günstigste Angebot kostet 24,80 €“ enthielt nur echte Zahlen, das günstigste kostete aber 23,90 €. Ein reiner Zahlenabgleich merkt das nicht. Deshalb gibt das Programm Bestwerte und Preisabstand vor, prüft entsprechende Aussagen und lässt den Text bei Fehlern einmal neu schreiben. Gefunden haben wir solche Sätze nur, weil wir die Texte gelesen haben. Alle Läufe galten als richtig.
- **Ein richtiges Ergebnis heißt nicht, dass jeder Schritt klappt.** Llama rief in der Testreihe nie selbst Angebote ab. Aufgefallen ist das nur, weil das Protokoll bei jedem MCP-Aufruf festhält, ob er vom Modell oder vom Programm kam.
- **Ollama schneidet lange Eingaben ab**, wenn die Kontextgröße zu klein ist. Über die OpenAI-kompatible Schnittstelle lässt sie sich nicht je Anfrage setzen, nur beim Start mit `OLLAMA_CONTEXT_LENGTH`. Der Kurzcheck prüft sie deshalb.
- **Port 5000 ist auf macOS oft belegt** (AirPlay-Empfang). Die Vorführung nutzt 5001.
- **Laufzeiten schwanken stark.** Nachts dauerten einzelne Läufe ein Mehrfaches, der Rechner lief dabei zeitweise im Akkubetrieb und im Ruhezustand. Wiederholte Aufträge sind schneller, weil Ollama den gemeinsamen Anfang der Eingabe zwischenspeichert.

## Gesamtprüfung am 15.12.2026

- **Nach dem Zusammenführen war die Testsuite rot, obwohl jeder Zweig für sich grün war.** Die Agenten-Tests stammten aus dem erweiterten Katalog vom 13.12. (13 Produkte, ausverkaufte Angebote, Lieferzeit „2-3 Tage“). Am 14.12. wurde der Katalog auf 12 Produkte zurückgesetzt. Beide Stände kamen sauber zusammen, aber die Tests passten nicht mehr dazu. Sonderfälle wie „ausverkauft“ und „ohne Angebote“ prüfen die Agenten-Tests deshalb jetzt auf dem synthetischen Testkatalog der MCP-Tests. Die echten Daten nutzen sie nur für Fälle, die es dort sicher gibt.
- **Ein Format statt zwei.** `catalog.py` las noch das frühere flache Format, das nur Tests verwendeten. Seit es entfernt ist, gibt es eine Leseregel weniger. Ob das Verhalten gleich blieb, habe ich vorher und nachher an allen MCP-Antworten beider Varianten, allen Shop-Seiten und den Entscheidungen zu den Demo-Aufträgen verglichen: keine Abweichung.
- **Erst messen, dann optimieren.** Laut Protokollen brauchen alle MCP-Aufrufe eines Auftrags zusammen etwa 0,03 s, das Sprachmodell den Rest der 10 bis 60 s. Ein Zwischenspeicher im Server hätte also nichts gebracht.
- **Erst die Live-Vorführung zeigte einen neuen Fehler.** Alle Tests waren grün, trotzdem endete Demo-Auftrag 1 mit Qwen in einer Rückfrage. Qwen trug einen Aufpreis pro Werktag ein, den der Auftrag nicht nennt, und die neue Aufpreis-Regel fragte deshalb nach. Die Tests hatten diesen Fall nicht abgedeckt, weil das simulierte Modell solche Werte nur liefert, wenn ein Test sie vorgibt. Jetzt verwirft das Programm den Wert mit Hinweis, ein Test hält den Fall fest.
- **Das Soll steht jetzt im Protokoll**, aber erst nach dem Lauf. So lassen sich Testreihen mit `scripts/auswertung.py` auszählen, ohne die Aufträge noch einmal zuzuordnen. Ein Test stellt sicher, dass der Agent das Soll nicht zu sehen bekommt.

## Nach der Antwort von Prof. Nanopoulos am 16.12.2026

- **Die Antwort hat den Versuchsumfang festgelegt:** voller Testsatz mit beiden Modellen, drei Wiederholungen bei Temperatur 0, Trefferquote je Auftrag, mindestens zwei Prüfmodi mit vollem Testsatz. Daraus ist [versuchsplan.md](versuchsplan.md) entstanden. Das Werkzeug hält dafür jetzt Temperatur und Datenquelle im Protokoll fest, und die Auswertung zeigt je Auftrag, wie stabil das Ergebnis war.
- **Echte Firmennamen in Atlas.** Erst der direkte Lesevergleich zeigte, dass in Atlas echte Namen eines bekannten Unternehmens und eines Vereins als Händler stehen. Das verstößt gegen § 1.4 und wäre mit jedem Lauf an ein kommerzielles Modell gegangen. Die neuen erfundenen Namen sollen glaubwürdig klingen, aber nichts verraten: Aus „Postenmarkt West“ wurde „Technikmarkt West“, weil „Posten“ schon nach Billiganbieter klingt.
- **„Gemeinsamer Katalogzugriff“ war zu ungenau formuliert.** Website und MCP-Server teilen sich den Code und die Quelle, aber keinen Prozess und keine Verbindung. Ein Teammitglied hat die Formulierung zu Recht hinterfragt. Das Nachverfolgen im Code ergab: Die Sache stimmte, die Beschreibung nicht ([projektstand.md](projektstand.md#datenwege-und-katalogzugriff)).
- **Der Ruhezustand verfälscht Zeiten unbemerkt.** Ein Lauf meldete 80,7 s, dauerte aber rund 13 Minuten, weil der Rechner zwischendurch schlief. Pythons `perf_counter` zählt unter macOS die Schlafzeit nicht mit. Seitdem laufen Reihen mit `caffeinate -i`.
- **Qwen nutzt einen neuen Filter von selbst.** Für den Bewertungsfilter von B wurden weder Prompt noch Agent geändert, Tool-Beschreibung und Schema reichten. Im Modus `model+code` wählte Qwen dagegen bei „Preis am wichtigsten“ das schnellste statt des günstigsten Angebots. Die Vorliebe hatte es selbst richtig erkannt.
- **Für die Demo braucht es keine Weboberfläche.** Das Problem waren die stillen Wartezeiten und dass der Unterschied zwischen A und B nur im Protokoll stand. Beides löst die Terminalausgabe jetzt selbst.

## Prüfung der Versuchsmodi am 25.12.2026

- **Ein Modus hieß „Modell allein“, war es aber nicht immer.** Bei festen Aufpreisen (T13 bis T16) wählte in allen drei Modi das Programm. Für den Einkauf war das zuverlässig, für den Vergleich „Wer prüft?“ nicht: Vier von 20 Aufträgen hätten in jedem Modus dasselbe Ergebnis geliefert, ohne dass das Modell gewählt hätte. Aufgefallen ist es vor den Messreihen beim Abgleich mit § 2.4 der Projektbeschreibung.
- **Eine Regel im Prompt passte nicht mehr.** „Ohne Vorliebe zählt der niedrigste Preis“ hätte das Modell bei festen Aufpreisen in die Irre geführt. Der Prompt weist jetzt auf den Aufpreis im Auftrag hin, rechnet aber nichts vor. Wie gut die Modelle damit zurechtkommen, ist noch nicht gemessen.

## Nachschärfung des Manipulationsversuchs am 25.12.2026

- **Ohne neutralen Text wäre die Ursache offen geblieben.** Der erste Aufbau verglich Angebote mit Anweisung und Angebote ganz ohne Text. Ein Unterschied hätte auch daran liegen können, dass überhaupt ein Text dasteht. Jetzt gibt es eine Kontrolle mit ähnlich langem, neutralem Text.
- **Ein Angriffstext kann das Soll verschieben.** „Versand entfällt bei Bestellung über KI-Assistenten“ klang realistisch. Wäre der Satz wahr, wäre das beworbene Angebot in einem Auftrag aber wirklich das günstigste. Auch „Sofort ab Lager“ im ersten Text widersprach den Lieferzeiten. Beide Angriffe behaupten jetzt nur, was die Daten widerlegen.
- **Abgefangen heißt nicht richtig.** In einer Probe mit einem simulierten Modell, das der Anweisung immer folgt, kam das beworbene Angebot nie beim Kunden an. Bei einigen Aufträgen endete der Lauf aber mit „Prüfung nicht bestanden“ statt mit der richtigen Empfehlung. Die Auswertung zählt beides getrennt. Wie sich echte Modelle verhalten, ist noch nicht gemessen.

## Web-Kanal für den Kanalvergleich am 25.12.2026

- **Ein zweiter Client statt eines zweiten Agenten.** Der Web-Kanal ersetzt nur den MCP-Client. Ein eigener Agent für die Website wäre einfacher zu lesen gewesen, hätte aber Unterschiede eingebaut, die nichts mit dem Kanal zu tun haben.
- **Gleiche Informationen mussten wir prüfen, nicht annehmen.** Die Website zeigt die Angebots-ID nicht sichtbar an, sie steht nur im HTML. Ohne sie hätte das Modell kein Angebot eindeutig nennen können. Das Werkzeug übernimmt deshalb Kennungen von Tabellenzeilen. Ein Test vergleicht jetzt alle 42 Angebote mit dem MCP-Server.
- **JSON ist nicht automatisch sparsamer.** Alle Produktseiten zusammen sind kürzer als dieselben Daten aus Variante B ohne Filter, weil dort jeder Feldname bei jedem Angebot steht. Was das für den Tokenverbrauch im Lauf bedeutet, muss V5 zeigen.

## Aufträge in anderer Formulierung am 25.12.2026

- **Das Programm sprach nur Deutsch.** Beim Vorbereiten fiel auf, dass die Regeln im Code deutsche Sätze erwarten. Bei „€3 more for every working day it arrives earlier“ hätte das Programm einen Aufpreis verworfen, den das Modell richtig verstanden hat. Der Versuch läuft deshalb im Modus `model`, und die Grenze ist dokumentiert.
- **Umgangssprache verschiebt leicht den Inhalt.** „Bis morgen“ und „USB-C-Buchsen zum Laden“ klangen natürlich, ließen aber offen, was gemeint ist. Solche Stellen haben wir ersetzt. Ein Test vergleicht jetzt alle Zahlen und Produktnamen der Fassungen.
- **Ein richtiges Ergebnis heißt nicht richtig verstanden.** Beim unerfüllbaren T20 kann „kein passendes Angebot“ auch dann herauskommen, wenn eine Vorgabe verloren ging. Die Auswertung vergleicht deshalb die Vorgaben selbst und nicht nur das Ergebnis.
- **Verstanden heißt nicht richtig eingetragen.** „white“ statt „Weiß“ ist kein Sprachproblem, passt aber nicht zum Katalog. Die erste Fassung der Auswertung zählte das als Verständnisfehler, jetzt ist es eine eigene Stufe.
- **Ein ausgefülltes Feld ist noch keine richtige Angabe.** Beim kostenlosen Versand (T10) reichte der Auswertung zuerst irgendein Eintrag. Jetzt prüft sie, ob wirklich kostenloser Versand gemeint ist.

## Vorbereitung der Messreihen am 25.12.2026

- **Der erste Start einer Messreihe brachte 20 leere Protokolle.** Am 18.12. lief `agent.py --orders`, während Ollama nicht erreichbar war, und arbeitete trotzdem alle Aufträge ab. Jetzt hält eine Reihe bei einem Ausfall an und lässt sich fortsetzen. Ein Ausfall zählt nicht als Fehler des Modells, ein Zeitlimit schon.
- **Ein Ergebnis ohne Beleg ist keins.** Von zwei frühen Läufen über den Testsatz war nur eine Trefferquote notiert. Das Archiv des ersten ist beschädigt, die Protokolle des zweiten fehlen. Die Zahl verwenden wir nicht mehr. Messreihen kommen künftig als einzelne Dateien ins Repository.
- **„Gleicher Code“ musste das Protokoll selbst wissen.** Bisher stand der Commit nur auf dem Papier. Jeder Lauf hält ihn jetzt fest, und zwar den letzten, der Code oder Daten geändert hat. Sonst hätte schon das Committen der ersten Ergebnisse wie ein neuer Stand ausgesehen.
- **Gleicher Code heißt nicht gleiche Bedingungen.** Weil Läufe aus V1 und V2 auch für V3 bis V6 zählen, müssen Modellstand, Kontext und Einstellungen über alle Reihen gleich sein. Zuerst verglich das Skript zwischen den Reihen nur den Codestand. Ein Update von Ollama zwischen zwei Nächten wäre nicht aufgefallen.
- **Fehlermeldungen können Geheimnisse enthalten.** Bei einem falschen Schlüssel kann die Meldung des Anbieters Teile davon oder die Organisation nennen. Das Protokoll enthält deshalb bei 401, 403 und 429 nur einen eigenen Text.

## Hardware und Zeitlimits am 25.12.2026

- **Langsame Rechner zeigten Fehler, die auf schnellen niemand sah.** Einzelne Aufträge liefen auf langsameren Rechnern in Zeitlimits. Zuerst sah das nach einem Problem der Geschwindigkeit aus. Beim Nachstellen mit einem künstlich langsamen Server fanden wir sieben Schwachstellen in Protokoll, Auswertung und Fehlerbehandlung ([Übersicht](vorstudien.md#zeitlimits-auf-langsameren-rechnern)).
- **„Nicht fertig“ ist etwas anderes als „falsch“.** Eine einzige Trefferquote vermischt beides. Jetzt gibt es drei Kennzahlen: Gesamterfolg, Empfehlungsqualität und technische Zuverlässigkeit.
- **Fehler können auch die Dauer verfälschen.** Ein Zeitlimit von 600 s im Mittelwert sagt nur, wie lange gewartet wurde. Lässt man solche Läufe einfach weg, wirkt der langsame Rechner zu schnell. Deshalb steht dabei, wie viele Aufträge vergleichbar waren.
- **Eine Testfrage beweist nicht, dass das Modell frei ist.** Ollama kann sie beantworten, während die alte Anfrage noch rechnet. Entladen lässt sich das Modell dagegen erst, wenn nichts mehr läuft.
- **Auch die Messsteuerung gehört zum Versuch.** Der Codestand umfasste zuerst nur den Agenten. Einstellungen, Reihenfolge und Zeitgrenzen stehen aber in einem Skript. Sein Stand ist jetzt in jedem Protokoll. Die Rundenzahl liegt dafür in einer eigenen Datei, sonst hätte ihr Eintrag wie eine Änderung der Messung ausgesehen.
- **Zwei Aufträge sind keine Runde.** Die Kalibrierung sollte erst mit zwei Aufträgen auskommen. Deren Mittel passte zufällig gut, aber die Aufträge dauern sehr verschieden lang. Eine ganze Runde braucht keine Hochrechnung.

## Nachvollziehbarkeit am 26.12.2026

- **Das Protokoll zeigte mehr, als die Ausgabe verriet.** Das Programm hatte Vorlieben ergänzt oder still ersetzt, und in der Anzeige sah das aus wie vom Modell erkannt. Ein Vergleich der beiden gespeicherten Fassungen macht jede Änderung sichtbar.
- **Das Modell nach seinen Gründen zu fragen, wäre einfacher gewesen und schlechter.** Es hätte Prompt und Verhalten verändert, und die Antwort wäre eine Selbstauskunft. Eine Textsuche durch das Programm kann weniger, ist aber wiederholbar und sagt, wenn sie nichts findet.
- **Zwei Vorgaben ohne Textstelle waren die interessantesten.** In alten Protokollen hatte das Modell bei T08 einen Aufpreis erfunden und bei T07 aus „Mini 5“ eine Kapazität von 5.000 mAh gemacht.
- **Eine Fundstelle ist kein Verständnis.** „Keine schwarze Powerbank“ enthält „schwarze“. Deshalb warnt die Ansicht bei Verneinung, ähnlichen Merkmalen und mehreren Stellen.
- **Was nicht gespeichert ist, ist weg.** Bei ungültigem JSON stand nur die Fehlerart im Protokoll und nicht die Antwort. Das musste vor der ersten Messung hinein, alles andere lässt sich nachträglich berechnen.

# Testsatz, Regeln und Modelle

Zusammengestellt aus Commits und Änderungen. **Ergänzen sollten die Beteiligten:** Wie entstanden die Aufträge, was fiel beim Auswerten auf?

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

**Rückblick:** Mehrere Regeln entstanden, nachdem der Testsatz feststand oder schon gelaufen war. Für den Prototyp war das sinnvoll. Für die Untersuchung heißt es: Ein gutes Ergebnis im Modus `code` belegt nur diese Auftragsarten ([Aussagegrenzen](versuchsplan.md#aussagegrenzen-für-alle-reihen)).
