# Entscheidungen und Alternativen

Warum das Projekt so aufgebaut ist, was dagegen sprach und wann wir es anders machen würden. Wie die Teile funktionieren, steht in [agent.md](agent.md) und [mcp_varianten.md](mcp_varianten.md), was unterwegs überrascht hat, in [lernweg.md](lernweg.md).

Bei jeder Alternative steht, wie gut wir sie kennen:

| Kennzeichen | Bedeutung |
|---|---|
| **erprobt** | war im Projekt eingebaut oder ist gelaufen |
| **überlegt** | wurde damals erwogen und verworfen, das ist in Notizen oder Commits belegt |
| **nachträglich** | erst am 26.12.2026 beim Schreiben verglichen, nicht ausprobiert |

Was erst die Messreihen zeigen können, ist mit **noch zu messen** markiert.

Zu Produktkategorie, Atlas, Render, Python und Flask gibt es keine Notizen aus der Zeit der Wahl. Die Gründe hat das Team am 26.12. formuliert und mit dem Projektstand abgeglichen.

## Grundlagen

### Powerbanks als Produktkategorie

Die Projektbeschreibung überlässt die Kategorie dem Team. Für die Untersuchung muss sich je Auftrag ein bestes Angebot berechnen lassen.

- **Warum Powerbanks:** Ihre Merkmale sind Zahlen oder ja/nein. Unser Katalog hat sieben technische Merkmale, zum Beispiel 5.000 bis 27.000 mAh, 15 bis 140 W und 105 bis 570 g. Dazu kommen Gesamtpreise von 11,90 bis 83,90 €, Versand von 0 bis 7,90 € und Lieferzeiten von 1 bis 6 Werktagen. Daraus entstehen echte Zielkonflikte, etwa viel Kapazität gegen wenig Gewicht (T18 ist deshalb unerfüllbar).
- **Nachteil:** Geschmack, Passform und Aussehen kommen kaum vor, nur die Farbe. Die Ergebnisse lassen sich eher auf andere Technikprodukte übertragen als auf Mode oder Möbel.
- **Alternative (nachträglich):** Kleidung oder Schuhe wären näher an vielen kleinen Shops. „Bequem“ oder „elegant“ hat aber kein berechenbares Soll.
- **Anders, wenn** gerade der Umgang mit weichen, beschreibenden Merkmalen untersucht werden soll.

### Python

- **Ausgangslage:** Website, MCP-Server, Agent, Messung und Auswertung sollen von sechs Personen verstanden werden. Die Sprache ist frei, laut Projektbeschreibung ist Python „für die meisten Teams der kürzeste Weg“ (§ 1.4).
- **Warum:** Für MCP gibt es ein offizielles SDK, für Sprachmodelle einen Client, der lokal wie kommerziell funktioniert, und das Lehrbeispiel des Kurses ist ebenfalls in Python. Website und MCP-Server können dasselbe Katalogmodul importieren. Tests brauchen nur `unittest`. Insgesamt genügen vier direkte Abhängigkeiten.
- **Nachteil:** Das MCP-SDK ändert sich schnell, Version 2 ist mit 1 nicht kompatibel. Deshalb sind alle Versionen festgelegt.
- **Alternative (nachträglich):** Java mit Spring Boot, dafür nennt das Begleitmaterial ein passendes Beispiel. Feste Typen helfen bei größeren Systemen, für unseren Umfang wäre es mehr Code und Einrichtung.
- **Anders, wenn** ein Unternehmen seinen Shop schon in Java, PHP oder .NET betreibt. Dann gehört der MCP-Server dorthin, wo die Produktdaten sind.

### Flask für die Website

Gebraucht werden eine Übersicht, eine Produktseite und eine Fehlerseite, nur lesend. Design wird nicht bewertet.

| Alternative | Dafür | Dagegen | Stand |
|---|---|---|---|
| **Flask** (gewählt) | rund 100 Zeilen mit HTML-Vorlagen, keine JavaScript-Werkzeuge | MCP läuft als zweiter Dienst | erprobt |
| FastAPI | könnte den MCP-Server im selben Dienst einbinden | Stärken bei Schnittstellen und Typprüfung, die wir für drei HTML-Seiten nicht brauchen | nachträglich |
| statische HTML-Dateien | noch einfacher, kein Server nötig | zeigen Änderungen in Atlas erst nach erneutem Erzeugen | nachträglich |
| fertiges Shopsystem | näher an der Praxis von KMU | Warenkorb, Konten und Bezahlung sind nicht gefordert und lenken von der Untersuchung ab | nachträglich |

### MongoDB Atlas, Render und die lokale Datei

- **Ausgangslage:** Am 9.12. lag der Katalog als JSON-Datei im Repository. Am 10.12. stellte das Team auf Atlas um (`bb19977`), am 12.12. kam die Datei als zweite, umschaltbare Quelle zurück (`5d30b95`).
- **Was Atlas und Render bringen:** Alle arbeiten an einem Katalog, ohne Dateien auszutauschen. Shop und MCP-Server sind unter fester Adresse erreichbar, auch wenn kein Laptop läuft. Weil beide bei jeder Anfrage neu lesen, wirkt eine Änderung sofort, ohne neues Deployment. Das kommt dem Betrieb eines echten Shops näher.
- **Was es kostet:** Internet, zwei Anbieter, Zugangsdaten in zwei Diensten und beim kostenlosen Render-Tarif bis zu einer Minute Wartezeit nach einer Pause. Hosting ist laut § 2.5 **nicht gefordert**. Es ist eine freiwillige Erweiterung und für keine Forschungsfrage nötig.
- **Was wir gelernt haben:** Ein gemeinsam änderbarer Katalog ist für Messungen ungeeignet. Atlas wich am 13. und 16.12. von der Datei ab und enthielt zeitweise echte Firmennamen.

| Alternative | Dafür | Dagegen | Stand |
|---|---|---|---|
| **beides, umschaltbar** (gewählt) | veröffentlichter Shop mit zentralen Daten, Messungen mit einer über Git eingefrorenen Datei | eine Einstellung mehr. Falsch gesetzt, lesen Shop und Server verschiedene Daten, das prüft ein Kurzcheck | erprobt |
| nur lokale Datei, lokaler Server | reproduzierbar, offline, keine Zugangsdaten | nicht von außen erreichbar, Änderungen nur über Git | erprobt (9.12.) |
| nur Atlas | eine einzige Quelle | ohne Zugangsdaten lief lokal nichts | erprobt (10. bis 12.12.) |
| relationale Datenbank | feste Struktur, gute Abfragen | für zwölf Produkte unnötig. Produkt mit Angeboten passt gut in ein Dokument | nachträglich |

- **Grenze:** Der ganze Katalog ist ein einziges Dokument. Für einen Shop mit Tausenden Produkten bräuchte es ein Dokument je Produkt und eine Suche in der Datenbank.
- **Für KMU:** Meist gibt es schon ein Shopsystem oder eine Warenwirtschaft. Übertragbar ist nicht Atlas, sondern der Grundsatz, Website und Schnittstelle aus derselben Quelle zu speisen.

## Schnittstelle

### Drei Tools

`search_products`, `get_product_details` und `get_offers` folgen dem Ablauf finden, verstehen, vergleichen. Alle lesen nur. Einen Kauf auszulösen, verlangt die Aufgabe nicht, und es wäre ein Risiko.

- **`compare_offers` (überlegt):** liefert nichts, was `get_offers` nicht schon hat. Der Vergleich ist außerdem gerade das, was wir am Agenten untersuchen.
- **Filter nach Kategorie (überlegt):** Es gibt nur eine Kategorie.
- **Ein einziges großes Tool (nachträglich):** weniger Aufrufe, aber sehr lange Antworten.
- **Suche, bei der alle Wörter vorkommen müssen (überlegt):** ergäbe bei ganzen Sätzen zu oft keine Treffer. Unsere zählt übereinstimmende Wörter und liefert dafür auch schwache Treffer. Für große Sortimente wäre eine echte Volltextsuche nötig.

### Variante A und B

§ 2.4 verlangt mindestens zwei Varianten. A ist knapp, B hat ausführliche Beschreibungen, Gesamtpreis, Filter und hilfreiche Fehlermeldungen.

- **Gewählt:** gleiche Tools mit gleichen Namen, vier Unterschiede als Bündel. A sortiert nach Angebots-ID, weil schon eine Sortierung nach Preis eine Hilfe wäre.
- **Nachteil:** Das Begleitmaterial rät, eine Sache nach der anderen zu ändern. Davon weichen wir ab. V3 zeigt, ob das Bündel hilft, aber nicht, welcher Teil.
- **Alternative (nachträglich):** je Unterschied eine eigene Variante. Das wären bis zu 180 zusätzliche Läufe, etwa sechs bis sieben Stunden. Fällt der Unterschied in V3 deutlich aus, wäre das die sinnvollste Folgeuntersuchung.
- **A mit weniger Tools (überlegt):** Dann hätte sich ein fünftes Merkmal geändert. Zur Zahl der Tools, die § 2.4 als möglichen Einfluss nennt, macht das Projekt deshalb keine Aussage.

### stdio statt HTTP

Der Agent startet den MCP-Server lokal selbst (stdio). Das braucht keinen Port und kein Netz, und die Messung hängt nicht von einem fremden Dienst ab. HTTP ist ebenfalls eingebaut und läuft auf Render (erprobt). Für fremde Assistenten wäre HTTP der richtige Weg, dann aber mit Zugriffsschutz und Begrenzung der Anfragen.

### Datenmodell

- **Der Gesamtpreis steht nicht in den Daten**, sondern wird berechnet. Gespeichert könnte er von Preis und Versand abweichen. Beträge sind ganze Cent, damit keine Rundungsfehler entstehen, und werden den Modellen in Euro gezeigt.
- **Website und MCP-Server nutzen ein Katalogmodul.** Eine eigene Datei nur für den MCP-Server (überlegt) hätte Widersprüche möglich gemacht.
- **Die Quelle wird ausdrücklich gesetzt**, nicht erkannt (überlegt). Sonst liest ein Dienst unbemerkt aus der falschen.
- **Lieferzeiten sind einheitlich.** Freitext wie „48h“ war als weiterer Fallstrick eingebaut (erprobt, 12.12., `807eef0`) und flog am selben Tag heraus, weil das Soll sonst Auslegungssache wird.

## Agent

### Eigene Agentenschleife statt Framework

- **Warum:** Wir müssen jeden Aufruf mit Aufrufer, Antwort und Dauer protokollieren und die Prüfung in drei Modi umschalten. Die Schleife selbst sind rund 40 Zeilen, und jede Person kann sie erklären.
- **Nachteil:** Zeitlimits, abgeschnittene Antworten und ungültiges JSON mussten wir selbst behandeln. Das war mehr Arbeit als gedacht ([Erfahrungen](vorstudien.md#zeitlimits-auf-langsameren-rechnern)).
- **Alternative (nachträglich):** LangChain oder ein vergleichbares Framework. Es nimmt diese Arbeit teilweise ab, verdeckt aber Zwischenschritte und bringt viele Abhängigkeiten mit.
- **Anders, wenn** ein Agent dauerhaft betrieben und um viele Werkzeuge erweitert wird.

### Drei Prüfmodi

§ 2.4 fragt, wer die Vorgaben prüfen soll. Laut E-Mail sind zwei Varianten Pflicht, die dritte lohnt sich.

| Modus | Dafür | Dagegen |
|---|---|---|
| `model` | einfachster Aufbau, versteht freie Formulierungen | niemand bemerkt eine falsche Wahl |
| `model+code` | Fehler bei Preis, Frist und Rangfolge fallen auf | Regeln müssen gepflegt werden, mehr Laufzeit |
| `code` | rechnet immer gleich, für die Vorführung am stabilsten | kann nur, wofür es Regeln gibt |

- **Wie sich das entwickelt hat (erprobt):** `model+code` prüfte zuerst nur Pflichtvorgaben. Qwen nannte dann ein Angebot das günstigste, obwohl ein günstigeres in derselben Antwort stand. Seit dem 17.12. wird auch die Rangfolge geprüft.
- **T13 bis T16 (erprobt):** Dort entschied bis zum 25.12. in allen Modi das Programm. Bequem für den Einkauf, aber für den Vergleich wertlos (`eaf6ea6`).
- **Noch zu messen (V2):** welcher Modus wie oft richtig liegt.

### Pflicht, Vorliebe und Gewichte

- Die Projektbeschreibung unterscheidet harte Bedingungen und gewichtete Präferenzen. Das Modell trägt beides in ein festes Schema ein. Freitext wäre flexibler, das Programm könnte ihn aber nicht prüfen.
- Die Gewichte hoch 3, mittel 2, niedrig 1 sind gesetzt und nicht aus Daten abgeleitet. Andere Werte könnten bei Zielkonflikten ein anderes Angebot ergeben.
- **Der Testsatz hängt davon nicht ab.** Zielkonflikte nennen dort ein Verhältnis („3 € mehr je Werktag früher“) oder eine Reihenfolge. Bei „Preis eher wichtiger als Lieferzeit“ gäbe es kein eindeutiges Soll. Dafür bleibt offen, wie gut der Agent mit unscharfen Vorlieben umgeht.

### Terminal, Protokoll und Detailansicht

- **Terminal statt Weboberfläche (überlegt):** Laut E-Mail genügt es und eine Oberfläche wird nicht bewertet. Es zeigt jeden Schritt, sieht aber nicht aus wie ein Produkt für Endkunden.
- **Ein Protokoll je Lauf:** Jeder Lauf lässt sich später nachlesen, ohne ihn zu wiederholen.
- **Textstellen sucht das Programm, nicht das Modell (überlegt):** Das Modell nach seinen Gründen zu fragen, hätte Prompt und Verhalten verändert und wäre eine Selbstauskunft. Die Suche ist wiederholbar, erkennt aber nicht jede Formulierung.

## Sprachmodelle

Verlangt sind zwei Modelle, idealerweise ein kommerzielles und ein lokales.

### Lokal: Qwen 3.5 mit 9B

- **Warum:** Das Begleitmaterial nennt `qwen3.5:9b` als „gute Ausgangswahl für Tool Calling“ auf Laptops mit 16 GB. Es kostet keine Gebühren, und die Daten bleiben auf dem Rechner.
- **Llama 3.1 8B (erprobt):** antwortete schneller, rief in der Entwicklungsphase aber selbst keine Angebote ab und erfand Pflichtmerkmale. Das sind Einzelbeobachtungen mit frühen Prompts. Llama bleibt als optionale Reihe eingebaut.
- **Nicht ausprobiert:** kleinere (`qwen3.5:4b`) und andere Modelle (`gemma4:e4b`). Dass Qwen das beste lokale Modell ist, behaupten wir nicht.

### Kommerziell: GPT-6 Luna

- **Warum der Wechsel:** Zuerst war `gpt-4o-mini` eingebaut und lief in wenigen Proben (erprobt). OpenAI schaltet es am **14. Januar 2027** ab und nennt `gpt-6-luna` als Ersatz. Mit dem alten Modell ließen sich die Messungen danach nicht mehr wiederholen. Umgestellt wurde am 21.12. (`2901300`).
- **Was für Luna spricht:** Function Calling und Structured Outputs werden unterstützt, beides braucht der Agent. OpenAI beschreibt es als Modell für „focused, high-volume tasks“, das passt zu vielen gleichartigen Läufen. Das ist eine Herstellerangabe.

| Herstellerangabe, Standardpreis je 1 Mio. Token | GPT-4o mini | GPT-6 Luna |
|---|---:|---:|
| Eingabe | 0,15 $ | 0,10 $ |
| Eingabe aus dem Zwischenspeicher | 0,075 $ | 0,01 $ |
| Ausgabe | 0,60 $ | 0,50 $ |
| Kontextfenster | 128.000 Token | 1.050.000 Token |
| größte Ausgabe | 16.384 Token | 128.000 Token |

Quellen, abgerufen am 26.12.2026: [Abschaltungen](https://developers.openai.com/api/docs/deprecations), [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna), [GPT-4o mini](https://developers.openai.com/api/docs/models/gpt-4o-mini).

- **Der Preis war ein zusätzlicher Grund, nicht der entscheidende.** Für unsere 60 Läufe rechnen wir mit etwa 0,13 $ statt 0,18 $. Erst bei vielen Anfragen am Tag zählt der Unterschied. Auch das größere Kontextfenster brauchen wir nicht, der größte Prompt der Entwicklungsphase hatte 12.674 Token.
- **Nachteil:** Für Luna nennt OpenAI keine datierte Version, für GPT-4o mini gab es eine. Ändert sich das Modell unter gleichem Namen, bemerken wir es nicht. Über unsere Schnittstelle (Chat Completions) funktionieren Tool-Aufrufe nur ohne Denkmodus. Einen Seed gibt es nicht, und ob Temperatur 0 angenommen wird, zeigt erst der erste Lauf.
- **Andere Anbieter (nachträglich):** nicht verglichen. Der Agent nutzt eine verbreitete Schnittstelle, ein Wechsel wäre meist eine Frage der Konfiguration.
- **Noch zu messen (V1):** ob Luna bei unseren Aufträgen genauer, schneller oder zuverlässiger ist als Qwen.

## Untersuchung

### Welche Zusatzfragen

Die Projektbeschreibung verlangt eine, die Folien nennen zwei. Wir haben drei gewählt. Sie decken Händler, Schnittstelle und Kundin ab.

| Frage | Entscheidung |
|---|---|
| Manipulation (V4) | gewählt: Sicherheitsrisiko, das jeden Marktplatz betrifft |
| Kanalvergleich (V5) | gewählt: beantwortet direkt, ob sich MCP lohnt |
| Formulierung (V6) | gewählt: echte Kunden schreiben nicht wie ein Testsatz |
| Form der Vorgaben | überlegt: bräuchte einen zweiten Eingabeweg und misst wie V6 vor allem das Verstehen |
| Umfang des Angebots | überlegt: Schon bei zwölf Produkten belegte ein Auftrag 12.674 von 16.384 Token. Mit mehr Produkten hätten wir vor allem die Kontextgrenze gemessen |

### Warum nicht alle Kombinationen

Alle Kombinationen aus Modell, Prüfmodus und MCP-Variante wären 720 Läufe, V1 bis V3 kommen mit 300 aus. Jede Reihe ändert gegenüber einer gemeinsamen Basis genau eine Größe. Das erfüllt die Vorgaben des Dozenten, zeigt aber keine Wechselwirkungen, etwa ob Luna weniger auf Variante B angewiesen ist als Qwen. Rechnung und offene Punkte stehen im [Versuchsplan](versuchsplan.md#warum-nicht-alle-kombinationen).

### Wiederverwendung, Teilmenge und Wiederholungen

- **Vergleichsläufe zählen mehrfach**, wenn sie genau die gebrauchte Bedingung sind. Das spart rund sechs Stunden. Bedingung ist ein gleicher Stand aller Versionen, das prüft das Skript. Nachteil: Ein Fehler in `v1-qwen` beträfe drei Vergleiche.
- **Nicht wiederverwendet** wird die erste Wahl aus `model+code` als Ersatz für `model` (überlegt). Gleiche Eingaben garantieren keine gleichen Antworten.
- **Neun statt 20 Aufträge** für die Zusatzfragen sind laut E-Mail erlaubt. Alle Auftragsarten kommen vor.
- **Drei Wiederholungen** gibt die E-Mail vor. **Temperatur 0** ist unsere Wahl, damit Läufe möglichst vergleichbar sind. Eine höhere Temperatur bräuchte fünf Wiederholungen und würde zeigen, wie stark Antworten im normalen Betrieb schwanken.

### Hardwarevergleich und Zeitlimits

- **Warum überhaupt:** Auf langsameren Rechnern liefen Aufträge in Zeitlimits. Für KMU ist wichtig, welche Hardware ein lokales Modell braucht. Es ist eine freiwillige Ergänzung ohne eigene Forschungsfrage.
- **Warum getrennt:** Sonst wäre der Rechner eine zusätzliche Einflussgröße in V1 bis V6. Diese Reihen laufen deshalb auf einem einzigen Rechner.
- **600 Sekunden je Anfrage auf allen Rechnern:** großzügig, damit ein langsamer Rechner nicht als schlechtes Modell erscheint. Eine Grenze je Rechner wäre bequemer, die Ausfälle wären dann aber nicht vergleichbar. Im Betrieb wäre die Grenze viel zu hoch, so lange wartet keine Kundin.
