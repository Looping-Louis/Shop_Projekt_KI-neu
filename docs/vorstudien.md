# Erfahrungen aus der Entwicklungsphase

Was die Läufe mit echten Sprachmodellen vom 12. bis 18.12.2026 gezeigt haben und was daraufhin geändert wurde. **Das sind keine Ergebnisse der Untersuchung.** Katalog, Prompts, Prüfmodi und Fehlerbehandlung haben sich seitdem geändert, und die Läufe folgten keinem festen Versuchsplan. Trefferquoten und Laufzeiten von damals stehen deshalb nicht mehr hier. In den Bericht kommen nur Ergebnisse aus [V1 bis V6](versuchsplan.md) und dem [Hardwarevergleich](hardware.md).

Die alten Protokolle liegen nicht im Repository. Erhalten sind sechs [Demo-Aufzeichnungen](../demo/aufzeichnungen) vom 16.12. Das heutige Programm kommt mit den dort aufgezeichneten Modellantworten zu denselben Ergebnissen.

## Zeitlimits auf langsameren Rechnern

Das Team hat den Agenten auf einem Firmenlaptop, einem MacBook Air und einem Windows-PC ausgeführt. **Beobachtet, aber nicht protokolliert:** Auf langsameren Rechnern liefen einzelne Aufträge in Zeitlimits. Dadurch entstanden teils falsche Testergebnisse und unvollständige Protokolle. Auf schnellen Rechnern fiel das nicht auf. Von Firmenlaptop und Windows-PC gibt es keine Protokolle, Zahlen dazu nennt das Projekt deshalb nicht.

Am 25.12. haben wir die Fehlerbehandlung daraufhin mit simulierten langsamen Servern untersucht:

| Schwachstelle | Folge | Verbesserung | Automatisch geprüft |
|---|---|---|---|
| Die abgelaufene Anfrage fehlte im Protokoll | Dauer und Stelle des Zeitlimits nicht nachvollziehbar | Jede Anfrage steht mit Dauer und Grund im Protokoll, dazu `error.kind` | ja |
| Lief der zweite Versuch ab, verschwand die erste Wahl des Modells | „Modellwahl richtig“ verlor genau diese Läufe | Jede Wahl wird sofort festgehalten | ja |
| Scheiterte in `code` erst die Begründung, war auch die Entscheidung verloren | richtige Entscheidung nicht von einer fehlenden unterscheidbar | Feld `decision`, eigene Spalten in der Auswertung | ja |
| Ein Zeitlimit zählte in „richtig von allen“ und in der mittleren Dauer mit | langsame Rechner wirkten schlechter in der Sache, und die Dauer enthielt Wartezeit | Gesamterfolg, Empfehlungsqualität und technische Zuverlässigkeit getrennt, Dauer nur aus abgeschlossenen Läufen | ja |
| Scheiterte schon der Verbindungsaufbau am Zeitlimit, galt das als Ergebnis des Modells | ein nicht erreichbarer Server sah aus wie ein Modellfehler | eigene Grenze von 10 s, zählt als Ausfall | ja |
| Ein hängender MCP-Aufruf hatte keine Grenze | Der Lauf wäre stehen geblieben | 120 s, zählt als Ausfall | ja |
| Eine abgelaufene Anfrage kann im Modellserver weiterrechnen | könnte den nächsten Lauf bremsen | Modell nach einem Zeitlimit entladen und neu laden | ja, mit simuliertem Ollama |

Ein Zeitlimit galt schon vorher als technischer Fehler, nie als Empfehlung oder „kein passendes Angebot“.

Eine zweite Ursache war nicht die Hardware: Qwen schrieb am 18.12. beim Abrufen einmal endlos weiter, bis das Zeitlimit griff. Seitdem begrenzt `LLM_MAX_TOKENS` jede Antwort.

## Wo Fehler entstanden

Einzelfälle, keine Häufigkeiten.

| Stelle | Beobachtung | Folge |
|---|---|---|
| Verstehen | Llama erfand ohne Beispiel im Prompt Pflichtmerkmale und meldete fälschlich „kein passendes Angebot“ | Beispiel im Prompt ergänzt |
| Verstehen | Qwen setzte einen Aufpreis je Werktag, der nicht im Auftrag stand. Der Agent fragte zurück, statt zu empfehlen | Der Wert wird mit Hinweis verworfen, wenn der Auftrag nicht von früherer Lieferung spricht |
| Verstehen | Qwen las „eine schwarze Powerbank“ als Wunsch statt als Pflicht. Die Wahl des Modells war richtig, das Programm änderte sie auf ein blaues Gerät | Eine Farbe direkt vor „Powerbank“ gilt als Pflicht |
| Abrufen | Llama übergab `get_product_details` eine Liste statt einer ID und wiederholte den Fehler | Hinweis im Prompt |
| Abrufen | Llama rief selbst keine Angebote ab | Im Modus `code` lädt das Programm nach, in den Modellmodi fehlen die Daten |
| Abrufen | Ein kommerzielles Modell (`gpt-4o-mini`, inzwischen durch `gpt-6-luna` ersetzt) suchte zu eng und bekam das passende Produkt nie zu sehen | Im Modus `code` lädt das Programm alle Produkte nach |
| Auswählen | Ohne Angebotsdaten erfand Llama ein Angebot | `model+code` erkennt das, `model` gibt es aus |
| Auswählen | Qwen nannte ein Angebot das günstigste, obwohl ein günstigeres in derselben Antwort stand | `model+code` prüft seit dem 17.12. auch die Rangfolge |
| Auswählen | Qwen wählte das schnellste Angebot, obwohl es „Gesamtpreis (hoch)“ selbst als Vorliebe erkannt hatte | ebenso |
| Begründen | Qwen verwechselte Tagesabstände und schrieb zu Unrecht „die einzige Variante“ | Prüfung des Textes und ein zweiter Versuch |

## Was die Läufe für den Versuchsplan bedeuten

- **Regeln und Testsatz sind nicht unabhängig.** Einige Korrekturen entstanden, nachdem Aufträge des Testsatzes gelaufen waren ([Aussagegrenzen](versuchsplan.md#aussagegrenzen-für-alle-reihen)).
- **Laufzeiten schwanken auch auf demselben Rechner.** Ollama speichert den Anfang der Eingabe zwischen, und Akkubetrieb oder Ruhezustand verändern Zeiten.
- **Fast die ganze Zeit braucht das Sprachmodell.** Schnellere MCP-Aufrufe brächten nichts Messbares. Das zeigen auch die Aufzeichnungen.
- **Ausfälle dürfen nicht zählen.** Am 18.12. lief eine Testreihe durch, obwohl Ollama aus war, und erzeugte nur leere Protokolle. Jetzt hält eine Reihe an.

## Was über Atlas herauskam

Atlas enthielt am 13.12. einen älteren Katalog ohne Verfügbarkeitsangaben. Mit dem damaligen Code hätte der Agent bei allen fünf Demo-Aufträgen kein passendes Angebot gefunden, das wurde mit der alten Datei nachgerechnet. Am 16.12. hat das Team das Dokument durch die Demodatei ersetzt ([README](../README.md#demokatalog-nach-atlas-übernehmen)). Danach lieferten Render-MCP und lokale Datei dieselben Daten, Feld für Feld verglichen.
