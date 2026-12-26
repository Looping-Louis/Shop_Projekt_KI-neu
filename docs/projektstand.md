# Projektstand gegen die Anforderungen

Stand: 26.12.2026. Grundlage sind die Projektbeschreibung (Thema 1), die Folien der Themenvorstellung und die Antwort von Prof. Nanopoulos auf die Fragen des Teams.

**Kurz:** Prototyp und Versuchsaufbau sind fertig und technisch geprüft. Die Untersuchung selbst fehlt noch: Von 462 geplanten Läufen ist keiner gemacht. Damit fehlen auch Bericht, Reflexion und Präsentation.

| Begriff | Bedeutung |
|---|---|
| implementiert | im Repository vorhanden |
| technisch geprüft | durch automatisierte Tests oder einen Kurzcheck bestätigt, meist mit simuliertem Sprachmodell. Sagt nichts darüber, wie gut ein echtes Modell ist |
| empirisch untersucht | mit echten Modellen nach [versuchsplan.md](versuchsplan.md) gemessen |

## Mindestumfang (§ 2.2 und § 2.3)

| Anforderung | Implementiert | Technisch geprüft | Beleg |
|---|---|---|---|
| Eine Kategorie, mindestens 10 Produkte mit je 2 bis 4 Angeboten, synthetisch | ja, 12 Powerbanks mit 42 Angeboten | ja | [Demokatalog](../tests/fixtures/demo_catalog.json) |
| Bewusste Fallstricke | ja, vier Arten. „Uneinheitliche Angaben“ fehlen bewusst ([Abweichungen](#abweichungen-die-in-den-bericht-gehören)) | ja, Tabellen aus der Katalogdatei berechnet | [fallstricke.md](fallstricke.md) |
| Website mit Produktliste und Produktseite | ja | ja | [app.py](../app.py), [test_shop.py](../tests/test_shop.py) |
| Website und MCP-Server aus einer Datenquelle, Widersprüche erkennen | ja | ja, der Kurzcheck vergleicht alle 42 Angebote | [catalog.py](../catalog.py), [demo_check.py](../scripts/demo_check.py) |
| Drei bis vier lesende Tools mit sorgfältigen Beschreibungen | ja, drei | ja, über den echten MCP-Client | [mcp_server.py](../mcp_server.py), [test_mcp_server.py](../tests/test_mcp_server.py) |
| Agent nutzt nur die Schnittstelle, nie die Datenbank | ja | ja, eigener Test | [agent.py](../agent.py), [test_agent.py](../tests/test_agent.py) |
| Empfehlung mit Begründung oder „kein passendes Angebot“ | ja | ja | [agent.md](agent.md) |
| Sprachmodell per Konfiguration austauschbar | ja, Qwen, Llama, `gpt-6-luna` | Qwen und Llama live in der Entwicklungsphase. **Luna noch nie live** | [agent.md](agent.md#konfiguration) |
| Nachvollziehbar zeigen, was der Agent tut (E-Mail) | ja, Tool-Aufrufe und Empfehlung immer, Textstellen, Herkunft und Rechnung mit `--details` | ja, an allen Aufträgen und Aufzeichnungen | [agent.md](agent.md#detailansicht), [test_trace.py](../tests/test_trace.py) |
| Harte Bedingungen und gewichtete Vorlieben | ja | ja | [agent.md](agent.md#bewertungsregeln) |
| Mindestens 20 Aufträge, vorab festgelegt, vier Auftragsarten, Soll berechnet | ja, 20 | ja | [testsatz.json](../testsatz.json) |
| Jeder Auftrag läuft mehrfach | Werkzeug fertig, drei Wiederholungen | ja | [messreihen.py](../scripts/messreihen.py) |

## Forschungsfragen (§ 2.4)

| Frage | Implementiert | Technisch geprüft | Empirisch untersucht |
|---|---|---|---|
| Entscheidungsqualität, Fehlerarten, Zahlen in der Begründung | ja, Tabellen je Auftragsart und Auftrag, Tabelle „Fehlerarten“ | ja | **nein** |
| Modellvergleich, voller Testsatz mit beiden Modellen (V1) | ja | ja, simuliert | **nein** |
| Wer prüft die Vorgaben? Drei Modi, voller Testsatz (V2) | ja | ja, simuliert | **nein** |
| Rolle der Schnittstelle, Variante A gegen B (V3) | ja | ja, simuliert | **nein** |
| Zusatzfrage Manipulation (V4) | ja, neutraler, offener und getarnter Text | ja, simuliert | **nein** |
| Zusatzfrage Kanalvergleich (V5) | ja, Website statt MCP | ja, simuliert | **nein** |
| Zusatzfrage Formulierung (V6) | ja, Umgangssprache und Englisch | ja, simuliert | **nein** |
| Empfehlungen, was ein Shop an der Schnittstelle bieten sollte | Gerüst in [business.md](business.md) | – | **nein**, erst nach V1 bis V6 |

Die Projektbeschreibung verlangt mindestens eine Zusatzfrage, die Folien mindestens zwei. Drei decken beides ab.

Läufe aus der [Entwicklungsphase](vorstudien.md) ersetzen keine dieser Reihen.

**Ergänzung ohne eigene Forschungsfrage:** Der [Hardwarevergleich](hardware.md) auf drei Rechnern ist implementiert und mit simuliertem Modell geprüft, aber noch nicht gemessen. Er stützt Reflexion und Business-Bezug.

## Lieferergebnisse und Bewertung (§ 1.5 und § 1.7)

| Kriterium | Gewicht | Stand | Was fehlt |
|---|---|---|---|
| Untersuchung und Ergebnisse | 30 % | Aufbau fertig | alle Messreihen, Auswertung, Untersuchungsbericht |
| Reflexion und Business-Bezug | 25 % | [Grundlage](business.md) vorhanden | Ergebnisse einsetzen, Empfehlungen ableiten, Text schreiben |
| Prototyp und technisches Verständnis | 20 % | erfüllt | jede Person sollte die Prüfmodi und den Weg der Daten erklären können |
| Präsentation mit Demo | 15 % | [Ablauf](demo.md) steht | Folien, neue Aufzeichnungen, Generalprobe |
| Lernweg und Dokumentation | 10 % | [Einträge](lernweg.md) zu allen Teilen | persönliche Erfahrungen zu Daten, Website, Testsatz und Auswertung |

## Lücken und ob sie vor den Messreihen zu schließen sind

| Lücke | Bewertung | Vorgehen |
|---|---|---|
| Kostenloser Versand wird vom Programm nicht geprüft | **nicht vorher beheben.** § 2.4 verlangt, übersehene Versandkosten als Fehler zu erkennen. Das ist abgedeckt: Der Gesamtpreis enthält immer den Versand. „Nur kostenloser Versand“ ist etwas anderes und kommt in einem von 20 Aufträgen vor (T10). Dort wäre das Soll auch ohne diese Vorgabe dasselbe. Ein eigenes Feld würde Prompt und Schema für alle Aufträge ändern | als Grenze im Bericht nennen. Die Auswertung von V6 prüft, ob das Modell die Vorgabe erkannt hat |
| Luna lief noch nie live | **vor V1 klären**, vor allem ob `temperature=0` angenommen wird | erster Lauf mit `--limit 1`, nach Freigabe |
| Regeln im Programm entstanden teils mit Blick auf den Testsatz | nicht heilbar, ohne den Testsatz zu ersetzen | als Grenze nennen ([Aussagegrenzen](versuchsplan.md#aussagegrenzen-für-alle-reihen)) |
| Das Programm liest den Auftragstext nur auf Deutsch | bekannt, betrifft `code` und `model+code` | V6 läuft im Modus `model` |
| A und B unterscheiden sich in vier Punkten zugleich | reicht für die Anforderung „mindestens zwei Varianten“ | Aussage auf das Bündel beschränken |
| MCP-Server schreibt Aufrufe nicht selbst mit (Tipp im Begleitmaterial 1.5) | nicht nötig. Der Agent protokolliert jeden Aufruf mit Argumenten und Antwort | – |
| Windows wurde nie praktisch geprüft | **vor dem Hardwarevergleich klären** | Tests und `messreihen.py hardware --load` auf jedem Rechner ([Anleitung](hardware.md#durchführen)) |
| Scheitert in `code` erst die Begründung, geht der Kunde leer aus | bekannt. Die Entscheidung steht im Protokoll und wird getrennt ausgewertet | als Empfehlung für den Betrieb nennen |

## Abweichungen, die in den Bericht gehören

| Thema | Was gilt | Begründung |
|---|---|---|
| Fallstrick „uneinheitliche Angaben“ | § 2.3 nennt ihn als Beispiel, das Team hat ihn am 12.12. entfernt | Lieferzeiten sind einheitlich in Werktagen, damit das Soll eindeutig bleibt ([lernweg.md](lernweg.md#entscheidungen)) |
| Form der Vorgaben | Der Agent bekommt nur natürliche Sprache | § 2.2 erlaubt beides |
| Produktbilder | Die interne Aufgabenverteilung nennt sie, die Projektbeschreibung nicht | Design wird nicht bewertet |
| Fehlende Verfügbarkeit | Ein Angebot ohne Angabe gilt als lieferbar, wenn die Lieferzeit bekannt ist | stammt vom früheren Atlas-Stand. Heute haben alle Angebote eine Angabe, die Regel greift nicht |

## Datenwege und Katalogzugriff

| Komponente | Bekommt die Daten über | Lokal (Demo, Tests, Messreihen) | Auf Render |
|---|---|---|---|
| Website ([app.py](../app.py)) | `load_catalog()` bei jedem Seitenaufruf | Datei, wenn `CATALOG_SOURCE=json` | Atlas |
| MCP-Server ([mcp_server.py](../mcp_server.py)) | `load_catalog()` bei jedem Tool-Aufruf | Datei, gestartet vom Agenten über stdio | Atlas, eigener Dienst, nur Variante B |
| Agent ([agent.py](../agent.py)) | nur die MCP-Tools | lokaler MCP-Server | Render-MCP über `--mcp-url` |
| Agent mit `--channel web` | nur die Website | lokale Website | – |

- **Gemeinsames Modul, getrennte Prozesse.** Website und MCP-Server teilen sich den Code in `catalog.py` und die eingestellte Quelle, aber keine Verbindung und keinen Zwischenspeicher. So legen beide Preise und Verfügbarkeit gleich aus.
- **Warum Messreihen und Demo die Datei nutzen.** Sie ist über den Commit eingefroren. Atlas kann jede Person im Team ändern, und tatsächlich wich der Stand dort am 13. und 16.12. von der Datei ab. Außerdem braucht die Demo so kein Internet.
- **Zugangsdaten.** `CATALOG_*` und `MONGODB_*` reicht der Agent nur an den Server weiter, den er startet. Ins Protokoll kommen Quelle und Pfad, nie die `MONGODB_URI`.
- **Render.** Am 16.12. ersetzte das Team den Atlas-Katalog durch die Demodatei. Render-Shop und Render-MCP zeigten danach dieselben 42 Angebote. Seitdem wurde das nicht erneut geprüft. Vor einer Nutzung den [Kurzcheck gegen Render](../README.md#demokatalog-nach-atlas-übernehmen) laufen lassen.

## Offene Aufgaben

1. **Code committen.** Danach Code, Kataloge und Aufträge bis zum Ende der Messreihen nicht mehr ändern.
2. **Hardware prüfen und kalibrieren** auf allen drei Rechnern, dann die Rundenzahl festlegen ([hardware.md](hardware.md#durchführen)). Erst nach Freigabe. Danach den Rechner für V1 bis V6 bestimmen.
3. **Messreihen** nach [versuchsplan.md](versuchsplan.md#messreihen-starten): 402 lokale Läufe, etwa 13 Stunden. Die 60 Läufe mit Luna erst nach Freigabe.
4. **Hardwarevergleich** `hw` auf allen drei Rechnern, höchstens fünf Stunden je Rechner.
5. **Von Hand auswerten:** auffällige Läufe nachlesen, bei V4 ordnen zwei Personen die Begründungen ein.
6. **Business-Teil** in [business.md](business.md) mit Ergebnissen füllen und Empfehlungen ableiten.
7. **Untersuchungsbericht und Reflexion** schreiben.
8. **Lernweg:** Wer Daten, Website, Testsatz und Auswertung gebaut hat, ergänzt eigene Erfahrungen in [lernweg.md](lernweg.md).
9. **Demo:** aus den Messreihen neue Aufzeichnungen wählen, Generalprobe nach [demo.md](demo.md).
10. **Präsentation** erstellen.
