# Vorstudien

Läufe mit echten Sprachmodellen vom 12. bis 18.12.2026. Sie dienten der Entwicklung und sind **nicht Teil der Messreihen V1 bis V6** ([versuchsplan.md](versuchsplan.md)). Seitdem haben sich Katalog, Prompts und Prüfmodi geändert. Die Zahlen zeigen Tendenzen und belegen keine Quoten.

| Zeitraum | Was lief | Katalog | Code | Wo liegen die Protokolle? |
|---|---|---|---|---|
| 12. bis 15.12. | fünf Demo-Aufträge mit Qwen und Llama, eine Stichprobe mit `gpt-4o-mini` | alt, andere Händler und Preise | ohne Rangfolgeprüfung in `model+code` | lokal beim Team, nicht im Repository |
| 16.12. | sechs Demo-Aufträge mit Qwen | heutiger Katalog | wie oben | sieben Läufe in [demo/aufzeichnungen](../demo/aufzeichnungen), übrige lokal |
| 18.12. | Testsatz mit Qwen, Variante B, `model+code` | heutiger Katalog | mit Rangfolgeprüfung, T13 bis T16 noch durch das Programm | [siehe unten](#läufe-mit-dem-testsatz-am-18122026) |

Keines dieser Protokolle enthält den Codestand. Das ist erst seit dem 25.12. so. Commit-Nummern in diesem Dokument beziehen sich auf das heutige Repository.

## Vorstudie vom 12. und 13.12.2026

Gemessen mit den fünf damaligen Demo-Aufträgen. Der Agent nutzte echte Aufrufe des Sprachmodells und einen lokalen MCP-Server über stdio mit synthetischen Demodaten. Das Soll wurde vorher unabhängig vom Agenten berechnet und nicht angepasst. [Demo-Aufträge](../demo/auftraege.json)

Der lokale Demokatalog hatte zum Messzeitpunkt 13 Produkte und 38 Angebote, vom 14. bis 15.12. dann 12 Produkte und 36 Angebote, seit dem 16.12. 12 Produkte und 42 Angebote. Die Soll-Angebote der fünf damaligen Aufträge sind auch im neuen Katalog dieselben, am 16.12. unabhängig nachgerechnet. Preise und Händler in den Tabellen unten gelten für den Stand vom 13.12.

**Umgebung:** Apple M4, 24 GB, macOS 27. Python 3.12.16, mcp 2.3.0, openai 3.68.0, Ollama 0.40.21, Kontext 16.384 Token, Temperatur 0, Seed 7, Denkmodus aus.

## Wer entscheidet? Läufe mit richtigem Ergebnis

| Modell | Variante | `code` | `model+code` | `model` |
|---|---|---|---|---|
| qwen3.5:9b | A | 15 von 15 | 5 von 5 | 4 von 5 |
| qwen3.5:9b | B | 15 von 15 | 4 von 5 | 4 von 5 |
| llama3.1:8b | A | 15 von 15 | 1 von 5 | 0 von 5 |
| llama3.1:8b | B | 15 von 15 | 1 von 5 | 0 von 5 |

`code` lief mit drei Wiederholungen je Auftrag, die beiden anderen Modi nur einmal. Das sind Hinweise und keine belastbaren Quoten, erst recht nicht für einen Vergleich von A und B.

Nach dieser Reihe wurde nur noch die Prüfung der Begründungstexte geändert (Prompt und Abgleich), nicht Verstehen, Abruf oder Auswahl. Mit der endgültigen Prüfung liefen danach alle fünf Aufträge noch einmal mit Qwen auf A und B: 10 von 10 richtig, alle Begründungen von Hand gelesen und inhaltlich richtig.

## Stichprobe mit gpt-4o-mini

`gpt-4o-mini` war das kommerzielle Modell, bevor das Team am 21.12.2026 auf `gpt-6-luna` umstieg. Für Luna gibt es noch keinen Lauf. Am 13.12.2026 liefen die fünf Aufträge je einmal mit dem kommerziellen Modell `gpt-4o-mini`: Variante B, Modus `code`, `CATALOG_SOURCE=json`, Temperatur 0, Seed 7. Alle fünf Ergebnisse entsprachen dem Soll, technische Fehler gab es keine.

Die Läufe brauchten zusammen 47.679 Eingabe- und 1.498 Ausgabetoken. Das entsprach rund 0,8 US-Cent bei den damaligen Listenpreisen von 0,15 $ je Million Eingabetoken und 0,60 $ je Million Ausgabetoken.

| Auftrag | Ergebnis | Dauer | MCP-Aufrufe vom Modell | MCP-Aufrufe vom Programm |
|---|---|---|---|---|
| preis | PB-006-A1 | 10,7 s | 4 | 1 |
| lieferzeit | PB-006-A3 | 9,4 s | 4 | 1 |
| unerfuellbar | kein passendes Angebot | 7,5 s | 3 | 2 |
| versandfalle | PB-005-A2 | 9,2 s | 5 | 24 |
| freie_suche | PB-009-A2 | 10,2 s | 7 | 24 |

- **Verstehen und Begründen:** Alle Vorgaben wurden richtig erkannt. Die fünf Begründungen sind von Hand gelesen, inhaltlich richtig und brauchten keinen zweiten Versuch.
- **Abruf:** Alle 23 Tool-Aufrufe des Modells waren gültig. Anders als Llama rief es in jedem Lauf selbst `get_offers` auf.
- **„freie_suche“ gelang nur dank des Programms.** Das Modell bekam das richtige Produkt PB-009 nie zu sehen (siehe nächster Abschnitt).

Das richtige Ergebnis ist also eine Leistung von Modell und Programm zusammen. Für einen Vergleich mit Qwen und Llama reicht ein Lauf je Auftrag nicht, außerdem fehlen Variante A und die beiden Modellmodi.

## Wo Fehler entstanden

| Stelle | Beobachtung | Folge |
|---|---|---|
| Verstehen | Llama erfand ohne Beispiel im Prompt bis zu neun Pflichtmerkmale und meldete fälschlich „kein passendes Angebot“ | Beispiel ergänzt. Danach wurden die fünf Aufträge richtig gelesen, ein freier Zusatzauftrag aber weiterhin nicht |
| Abruf | Llama rief `get_product_details` mit einer Liste `product_ids` auf und wiederholte den Fehler siebenmal | Hinweis im Prompt, der Fehler trat nicht mehr auf |
| Abruf | Llama rief in keinem Lauf der Reihe selbst `get_offers` auf | im Modus `code` lädt das Programm nach, in den Modellmodi fehlen die Angebote |
| Abruf | `gpt-4o-mini` suchte bei „freie_suche“ nach „Powerbank 20000mAh 65W USB-C“ und bekam 10 der damals 13 Produkte, PB-009 war nicht dabei. Die drei Produkte, die es danach prüfte, hatten kein passendes Angebot | im Modus `code` lädt das Programm alle Produkte nach und findet PB-009-A2. In den Modellmodi hätte das richtige Angebot gefehlt |
| Auswahl | Ohne Angebotsdaten erfand Llama Angebote („O-001“, 24,99 €) | `model+code` erkennt das, `model` gibt sie aus |
| Auswahl | Qwen wählte (B, „preis“) 24,80 € als „günstigstes“ Angebot, obwohl 23,90 € in derselben Antwort stand | `model+code` erkannte das damals nicht, weil alle harten Vorgaben erfüllt waren. Seit dem 17.12. prüft das Programm auch die Rangfolge und korrigiert die Wahl |
| Auswahl | Qwen wählte (A, „freie_suche“, Modus `model`) 41,90 € statt 39,80 € und begründete das mit der schnelleren Lieferung | verlangt war „möglichst günstig“ |
| Verstehen | Qwen setzte am 15.12. beim Auftrag „preis“ einen Aufpreis von 1 € pro eingespartem Werktag, der im Auftrag nicht vorkommt. Der Agent antwortete mit einer Rückfrage statt mit PB-006-A1 | Wert wird jetzt mit Hinweis verworfen. Eine Rückfrage kommt nur noch, wenn der Auftrag von früherer oder schnellerer Lieferung spricht |
| Begründung | Qwen schrieb „das günstigste … 24,80 €“, „drei Werktage länger“ (richtig: zwei) und „die einzige Variante“ (richtig: eine von drei) | Prüfung und zweiter Versuch ergänzt |
| Auswahl | Qwen wählte am 16.12. (neuer Katalog, B, „preis“, Modus `model+code`) PB-006-A3 für 26,90 € mit „der niedrigste Preis unter den schnellsten Lieferzeiten“, obwohl es selbst „Gesamtpreis (hoch)“ erkannt hatte. Richtig: PB-006-A1 für 23,90 € | `model+code` ließ das damals durch, weil alle harten Vorgaben erfüllt waren. Seit dem 17.12. prüft das Programm auch die Rangfolge und korrigiert die Wahl. Aufzeichnung: [preis_model+code.json](../demo/aufzeichnungen/preis_model+code.json) |
| Verstehen | Qwen las am 18.12. bei T11 „eine schwarze Powerbank“ in zwei Läufen auf zwei Rechnern als Wunsch. Das Modell wählte trotzdem das richtige schwarze Angebot, `model+code` korrigierte auf ein günstigeres blaues | Eine Farbe direkt vor „Powerbank“ gilt jetzt als Pflicht |
| Abruf | Qwen schrieb am 18.12. beim Abrufen endlos weiter, bis der Kontext fast voll war (T02 in Lauf 2, wahrscheinlich auch T09 in Lauf 1, siehe [Läufe mit dem Testsatz](#läufe-mit-dem-testsatz-am-18122026)). Der Lauf brach erst am Zeitlimit von 1.800 bzw. 1.200 s ab | `LLM_MAX_TOKENS` begrenzt jede Antwort, standardmäßig auf 2.048 Token |

Im Modus `model+code` kam Llama beim unerfüllbaren Auftrag nur zufällig zum richtigen Ergebnis: Die erste Wahl war ein erfundenes Angebot, die zweite „kein passendes Angebot“.

## Laufzeiten

Mit Qwen am Netzteil, jeweils erster Lauf und Wiederholungen. Wiederholungen sind schneller, weil Ollama den Anfang der Eingabe zwischenspeichert.

| Auftrag | Variante B | Variante A |
|---|---|---|
| Modell genannt (Demo 1 bis 3) | 17 bis 54 s | 27 bis 74 s |
| freie Suche über alle Produkte | 61 bis 117 s | 72 bis 166 s |

Mit `gpt-4o-mini` dauerten alle fünf Aufträge 7,5 bis 10,7 s (Variante B, je ein Lauf). Diese Zeiten hängen von der Internetverbindung und vom Anbieter ab.

**Wo die Zeit bleibt.** Mittelwerte aus den Protokollen im Modus `code`, Qwen, Variante B: 58 s je Auftrag, davon etwa 40 s Abruf durch das Modell, 10 s Begründung und 7,5 s Verstehen. Alle MCP-Aufrufe zusammen brauchten 0,03 s, bei `gpt-4o-mini` 0,05 s von 9,4 s. Variante A dauerte mit Qwen im Mittel 69 s.

Ein Zwischenspeicher im MCP-Server oder ein schnellerer Katalogzugriff brächte deshalb nichts Messbares. Der einzige große Hebel wäre, im Modus `code` den Abruf durch das Modell wegzulassen, weil das Programm ohnehin nachlädt. Dann unterschieden sich die Modi aber nicht mehr nur darin, wer entscheidet, und die bisherigen Messungen wären nicht mehr vergleichbar. Deshalb bleibt der Ablauf, wie er ist.

## Läufe mit dem Testsatz am 18.12.2026

Qwen, Variante B, Modus `model+code`, je eine Wiederholung der 20 Aufträge:

| Lauf | Ergebnis | Belegt? |
|---|---|---|
| Lauf 1 und Lauf 2 (zwei Rechner) | laut Notiz je 18 von 20 richtig | **nein.** Das Archiv von Lauf 1 (`docs/Tests_Lauf1.zip`, bis zum 20.12. im Repository) ist beschädigt und lässt sich nicht entpacken, auch das Original nicht. Protokolle von Lauf 2 fehlen. Die Quote gehört nicht in den Bericht |
| Wiederholung am Nachmittag auf dem Mac, nach den Korrekturen (Farbe als Pflicht, Antwortgrenze) | 20 von 20 richtig, erste Wahl des Modells 15 von 16 richtig | Protokolle liegen lokal beim Team, nicht im Repository |

- Bei T13 bis T16 wählte damals das Programm, deshalb gibt es dort keine Modellwahl.
- Die Korrekturen entstanden, nachdem das Team Ergebnisse des Testsatzes gesehen hatte. Ein gutes Ergebnis danach ist deshalb kein unabhängiger Beleg ([Aussagegrenzen](versuchsplan.md#aussagegrenzen-für-alle-reihen)).
- Seit dem 25.12. sind Prompt und Modi geändert. Die Läufe zählen nicht zu V1.
- Dauer je Lauf 35 bis 311 s, im Mittel 124 s ohne T13 bis T16. Darauf beruht die Zeitschätzung der Messreihen.

## Weitere Prüfungen

| Prüfung | Ergebnis |
|---|---|
| Automatische Tests am 15.12.2026: 90, davon 48 für den Agenten (simuliertes Modell, echter MCP-Server in A und B) | alle bestanden, mit und ohne `CATALOG_SOURCE=json` |
| Automatische Tests am 16.12.2026 nach Katalogwechsel und Erweiterungen: 101, davon 56 für den Agenten, 37 für den MCP-Server | alle bestanden, mit und ohne `CATALOG_SOURCE=json` |
| Live am 16.12.2026, neuer Katalog, Qwen, Ollama 0.40.22, `--runs-dir laeufe/demo-1612`: alle sechs Demo-Aufträge mit B, Fall „bewertung“ insgesamt viermal mit B und viermal mit A, Gegenlauf ohne Mindestbewertung, je ein Lauf `model+code` („preis“) und `model` („versandkosten“) | Modus `code`: alle 14 Läufe im Soll, B 15 bis 74 s, A 33 bis 34 s (ein weiterer A-Lauf war durch den Ruhezustand gestört). Qwen nutzte in B bei „bewertung“ jedes Mal den Filter `min_seller_rating`. `model`: im Soll, 90 s. `model+code`: Abweichung, siehe [Wo Fehler entstanden](#wo-fehler-entstanden) |
| Kurzcheck am 16.12.2026 lokal und gegen Render | lokal 12 Produkte und 42 Angebote, Shop und MCP gleich. Eine absichtlich veränderte Katalogkopie wurde erkannt. Render-Shop gegen Render-MCP vor dem Upload: 12 Produkte und 36 Angebote gleich (alter Atlas-Stand) |
| Render nach dem Atlas-Upload am 16.12.2026, nur lesend | Kurzcheck: Render-Shop und Render-MCP gleich, 12 Produkte und 42 Angebote. Render-MCP gegen die lokale Datei: alle Angebote und Produktdetails Feld für Feld gleich. `min_seller_rating` fehlte auf Render, weil der Code damals nicht gepusht war |
| Sieben Aufzeichnungen vom 16.12. abgespielt, Shop-Links per HTTP gegen die Shop-Seite geprüft | Zeile vorhanden, Händler, Preis, Versand und Gesamtpreis gleich |
| HTTP-Verbindung (`--mcp-url`), je ein Auftrag mit A und B | richtiges Ergebnis |
| Live-Vorführung am 15.12.2026 mit dem Stand nach der Gesamtprüfung: Kurzcheck, Demo 1 bis 3 mit A und B über stdio, „lieferzeit“ über HTTP (Variante B), drei Aufzeichnungen, Shop-Seite PB-006. Qwen, Ollama 0.40.22 | alle Ergebnisse wie im Soll, nach der Korrektur des Aufpreises (siehe [Wo Fehler entstanden](#wo-fehler-entstanden)). Dauer B 44 bis 54 s, A 44 bis 73 s |
| Dialog mit zwei Aufträgen nacheinander | beide bearbeitet, sauber beendet |
| Vier empfohlene Angebote gegen die Shop-Seite | Preis, Versand, Gesamtpreis, Lieferzeit und Bewertung gleich |
| MCP-Server (Variante B) mit MongoDB Atlas: `search_products("Powerbank")` | Zugriff funktioniert, kein Fehler, 10 Treffer wie mit der lokalen Datei |
| Atlas gegen den lokalen Demokatalog (13.12.2026) | Atlas 12 Produkte und 36 Angebote, lokal damals 13 und 38. Alle Produkte wichen ab, siehe unten |
| MCP-Server nicht erreichbar, Modellserver aus, Modell fehlt, Zeitlimit, ungültige Einstellung | verständliche Meldung, Exit-Code 2 |

**Atlas enthielt bei der Prüfung einen älteren Katalog.** Umfang und Abweichungen passen zur ersten Fassung des Demokatalogs (Commit 74d593d). Dort fehlt bei allen 36 Angeboten die Verfügbarkeitsangabe. Mit dem damaligen Code hätte der Agent bei allen fünf Demo-Aufträgen kein passendes Angebot gefunden. Das wurde mit der alten Datei nachgerechnet. Die Produktsuche allein zeigte die Abweichung nicht, denn ihre 10 Treffer waren in beiden Fassungen gleich.

**Lesevergleich und Upload am 16.12.2026.** Vor dem Upload enthielt Atlas noch den alten Stand mit 36 Angeboten, ohne `availability` und mit drei echten Firmennamen. Das Team hat das Dokument danach durch die neue Demodatei ersetzt ([README](../README.md#demokatalog-nach-atlas-übernehmen)). Seitdem liefern Render-MCP und lokale Datei dieselben Daten.

**Vom 14. bis 15.12.2026 passte der Stand rechnerisch.** Seitdem gilt ein Angebot ohne Verfügbarkeitsangabe als lieferbar, wenn seine Lieferzeit bekannt ist. Mit dieser Regel ergibt die alte Fassung 74d593d über `catalog.py` genau denselben Katalog wie die Demodatei vom 15.12.2026. Verglichen wurden die beiden lokalen Fassungen.
