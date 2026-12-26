# Projektstand gegen die Anforderungen

Stand: 26.12.2026. Grundlage sind die Projektbeschreibung (Thema 1), Begleitmaterial, Folien der Themenvorstellung, das Gespräch mit Prof. Nanopoulos und seine Antwort auf die Fragen des Teams.

**Kurz:** Prototyp und Versuchsaufbau sind fertig und technisch geprüft. Die Untersuchung selbst fehlt noch: Von 462 geplanten Läufen ist keiner gemacht. Damit fehlen auch Bericht, Reflexion und Präsentation, zusammen der größte Teil der Note.

| Begriff | Bedeutung |
|---|---|
| umgesetzt | im Repository vorhanden |
| geprüft | durch automatisierte Tests oder einen Kurzcheck bestätigt, meist mit simuliertem Sprachmodell. Sagt nichts darüber, wie gut ein echtes Modell ist |
| untersucht | mit echten Modellen nach [versuchsplan.md](versuchsplan.md) gemessen |

## Pflicht: Prototyp (§ 2.2, § 2.3, E-Mail)

Alles umgesetzt und geprüft, Ausnahmen stehen dabei.

| Anforderung | Umsetzung | Beleg |
|---|---|---|
| Eine Kategorie, mindestens 10 Produkte mit je 2 bis 4 Angeboten, synthetisch | 12 Powerbanks mit 42 Angeboten | [Demokatalog](../tests/fixtures/demo_catalog.json) |
| Bewusste Fallstricke | vier Arten. „Uneinheitliche Angaben“ fehlen bewusst ([Abweichungen](#abweichungen-die-in-den-bericht-gehören)) | [fallstricke.md](fallstricke.md) |
| Website mit Produktliste und Produktseite | ja | [app.py](../app.py), [test_shop.py](../tests/test_shop.py) |
| Website und MCP-Server aus einer Datenquelle, Widersprüche erkennen | gemeinsames Katalogmodul, der Kurzcheck vergleicht alle 42 Angebote | [catalog.py](../catalog.py), [demo_check.py](../scripts/demo_check.py) |
| Drei bis vier lesende Tools mit sorgfältigen Beschreibungen | drei | [mcp_server.py](../mcp_server.py), [test_mcp_server.py](../tests/test_mcp_server.py) |
| Agent nutzt nur die Schnittstelle, nie die Datenbank | ja, eigener Test | [agent.py](../agent.py), [test_agent.py](../tests/test_agent.py) |
| Harte Bedingungen, gewichtete Vorlieben, Empfehlung mit Begründung oder „kein passendes Angebot“ | ja | [agent.md](agent.md#bewertungsregeln) |
| Sprachmodell per Konfiguration austauschbar | Qwen, Llama, `gpt-6-luna`. **Luna lief noch nie live** | [agent.md](agent.md#konfiguration) |
| Zeigen, welche Tools der Agent aufruft und was er empfiehlt | im Terminal, Textstellen und Rechnung mit `--details` | [agent.md](agent.md#detailansicht), [test_trace.py](../tests/test_trace.py) |
| Mindestens 20 Aufträge, vorab festgelegt, vier Auftragsarten, Soll berechnet | 20, Soll am 26.12. unabhängig nachgerechnet | [testsatz.json](../testsatz.json) |

## Pflicht, Empfehlung und Freiwilliges in der Untersuchung (§ 2.4, E-Mail, Folien)

Alle Reihen sind umgesetzt und mit simuliertem Modell geprüft. **Untersucht ist noch keine.**

| Frage | Einordnung | Reihe |
|---|---|---|
| Entscheidungsqualität und Fehlerarten, Zahlen in der Begründung | Pflicht | alle, Tabelle „Fehlerarten“ |
| Modellvergleich, voller Testsatz, 3 Wiederholungen | Pflicht. Ein kommerzielles und ein lokales Modell sind die empfohlene Kombination | V1 |
| Wer prüft die Vorgaben? | zwei Modi Pflicht, der dritte empfohlen | V2, drei Modi |
| Rolle der Schnittstelle, mindestens zwei Varianten | Pflicht | V3 |
| Zusatzfragen | Pflicht ist eine laut Projektbeschreibung, zwei laut Folien. Die dritte ist freiwillig | V4 Manipulation, V5 Kanal, V6 Formulierung |
| Empfehlungen, was ein Shop bieten sollte | Pflicht, erst nach V1 bis V6 | Gerüst in [business.md](business.md) |
| Hardwarevergleich, Detailansicht, veröffentlichter Shop und MCP-Server | freiwillig | [hardware.md](hardware.md), [README](../README.md#auf-render-deployen) |

**Zahl der Tools: keine Lücke, aber eine Einschränkung.** § 2.3 verlangt drei bis vier Tools, § 2.4 mindestens zwei Varianten der Schnittstelle. Beides ist erfüllt. § 2.4 nennt außerdem Zuschnitt und Zahl der Tools als mögliche Einflüsse. Die Zahl ist bei uns in beiden Varianten gleich, dazu kann das Projekt nichts sagen ([Begründung](entscheidungen.md#variante-a-und-b)).

## Lieferergebnisse und Bewertung (§ 1.5, § 1.7)

| Kriterium | Gewicht | Stand | Was fehlt |
|---|---|---|---|
| Untersuchung und Ergebnisse | 30 % | Aufbau fertig | alle Messreihen, Auswertung, Untersuchungsbericht |
| Reflexion und Business-Bezug | 25 % | [Grundlage](business.md) vorhanden | Ergebnisse einsetzen, Empfehlungen ableiten, Text schreiben |
| Prototyp und technisches Verständnis | 20 % | erfüllt, Gründe in [entscheidungen.md](entscheidungen.md) | jede Person sollte Prüfmodi, Datenwege und Entscheidungen erklären können |
| Präsentation mit Demo | 15 % | [Ablauf](demo.md) steht | Folien, neue Aufzeichnungen, Generalprobe |
| Lernweg und Dokumentation | 10 % | [Einträge](lernweg.md) zu allen Teilen | persönliche Erfahrungen zu Daten, Website, Testsatz und Auswertung |

**Woraus der Bericht entsteht:**

| Kapitel | Quelle | Fertig? |
|---|---|---|
| Fragestellung und Business-Bezug | [business.md](business.md) | Entwurf |
| Prototyp und Entscheidungen | [entscheidungen.md](entscheidungen.md), [agent.md](agent.md), [mcp_varianten.md](mcp_varianten.md) | ja |
| Vorgehen und Testaufbau | [versuchsplan.md](versuchsplan.md), [fallstricke.md](fallstricke.md) | ja |
| Ergebnisse | `messreihen.py auswertung v1` bis `v6` und `hw` | nein |
| Aussagegrenzen | [versuchsplan.md](versuchsplan.md#aussagegrenzen-für-alle-reihen), [hardware.md](hardware.md#grenzen) | ja, nach den Läufen ergänzen |
| Reflexion und Empfehlungen für KMU | [business.md](business.md#weg-zur-empfehlung) | Gerüst |
| Lernweg | [lernweg.md](lernweg.md), [vorstudien.md](vorstudien.md) | persönliche Einträge fehlen |

## Lücken und ob sie vor den Messreihen zu schließen sind

| Lücke | Bewertung | Vorgehen |
|---|---|---|
| Luna lief noch nie live | **vor V1 klären**, vor allem ob `temperature=0` angenommen wird | erster Lauf mit `--limit 1`, nach Freigabe |
| Windows wurde nie praktisch geprüft | **vor dem Hardwarevergleich klären** | Tests und `messreihen.py hardware --load` auf jedem Rechner ([Anleitung](hardware.md#durchführen)) |
| Kostenloser Versand wird vom Programm nicht geprüft | **nicht vorher beheben.** § 2.4 verlangt, übersehene Versandkosten zu erkennen, das ist abgedeckt. „Nur kostenloser Versand“ kommt in einem von 20 Aufträgen vor (T10), das Soll wäre auch ohne die Vorgabe dasselbe. Ein eigenes Feld würde Prompt und Schema für alle Aufträge ändern | als Grenze nennen. V6 prüft, ob das Modell die Vorgabe erkannt hat |
| Regeln im Programm entstanden teils mit Blick auf den Testsatz | nicht heilbar, ohne den Testsatz zu ersetzen | als Grenze nennen ([Aussagegrenzen](versuchsplan.md#aussagegrenzen-für-alle-reihen)) |
| Das Programm liest den Auftragstext nur auf Deutsch | betrifft `code` und `model+code` | V6 läuft im Modus `model` |
| Scheitert in `code` erst die Begründung, geht der Kunde leer aus | Die Entscheidung steht im Protokoll und wird getrennt ausgewertet | als Empfehlung für den Betrieb nennen |
| MCP-Server schreibt Aufrufe nicht selbst mit (Tipp im Begleitmaterial 1.5) | nicht nötig, der Agent protokolliert jeden Aufruf | – |

## Abweichungen, die in den Bericht gehören

| Thema | Was gilt | Begründung |
|---|---|---|
| Fallstrick „uneinheitliche Angaben“ | § 2.3 nennt ihn als Beispiel, das Team hat ihn am 12.12. entfernt | Lieferzeiten sind einheitlich in Werktagen, damit das Soll eindeutig bleibt |
| Mehrere Unterschiede zwischen A und B | Das Begleitmaterial rät, eine Sache nach der anderen zu ändern | vier Punkte als Bündel, die Aussage bleibt darauf beschränkt ([entscheidungen.md](entscheidungen.md#variante-a-und-b)) |
| Form der Vorgaben | Der Agent bekommt nur natürliche Sprache | § 2.2 erlaubt beides |
| Produktbilder | Die interne Aufgabenverteilung nennt sie, die Projektbeschreibung nicht | Design wird nicht bewertet |
| Fehlende Verfügbarkeit | Ein Angebot ohne Angabe gilt als lieferbar, wenn die Lieferzeit bekannt ist | stammt vom früheren Atlas-Stand. Heute haben alle Angebote eine Angabe |

## Datenwege

| Komponente | Bekommt die Daten über | Lokal (Demo, Tests, Messreihen) | Auf Render |
|---|---|---|---|
| Website ([app.py](../app.py)) | `load_catalog()` bei jedem Seitenaufruf | Datei, wenn `CATALOG_SOURCE=json` | Atlas |
| MCP-Server ([mcp_server.py](../mcp_server.py)) | `load_catalog()` bei jedem Tool-Aufruf | Datei, gestartet vom Agenten über stdio | Atlas, eigener Dienst, nur Variante B |
| Agent ([agent.py](../agent.py)) | nur die MCP-Tools | lokaler MCP-Server | Render-MCP über `--mcp-url` |
| Agent mit `--channel web` | nur die Website | lokale Website | – |

- **Gemeinsames Modul, getrennte Prozesse.** Website und MCP-Server teilen sich den Code in `catalog.py` und die eingestellte Quelle, aber keine Verbindung und keinen Zwischenspeicher.
- **Zugangsdaten.** `CATALOG_*` und `MONGODB_*` reicht der Agent nur an den Server weiter, den er startet. Ins Protokoll kommen Quelle und Pfad, nie die `MONGODB_URI`.
- **Render.** Am 16.12. zeigten Render-Shop und Render-MCP dieselben 42 Angebote wie die Datei. Seitdem wurde das nicht erneut geprüft. Vor einer Nutzung den [Kurzcheck gegen Render](../README.md#demokatalog-nach-atlas-übernehmen) laufen lassen.

## Offene Aufgaben

1. **Code committen.** Danach Code, Kataloge und Aufträge bis zum Ende der Messreihen nicht mehr ändern.
2. **Hardware prüfen und kalibrieren** auf allen drei Rechnern, dann Rundenzahl und Rechner für V1 bis V6 festlegen ([hardware.md](hardware.md#durchführen)).
3. **Messreihen** nach [versuchsplan.md](versuchsplan.md#messreihen-starten): 402 lokale Läufe, etwa 13 Stunden, und 60 Läufe mit Luna.
4. **Hardwarevergleich** `hw`, höchstens fünf Stunden je Rechner.
5. **Von Hand auswerten:** auffällige Läufe nachlesen, bei V4 ordnen zwei Personen die Begründungen ein.
6. **Empfehlungen, Untersuchungsbericht und Reflexion** schreiben.
7. **Lernweg** um persönliche Erfahrungen ergänzen, auch zum Einsatz generativer KI (§ 1.4).
8. **Präsentation:** Aufzeichnungen wählen, Folien, Generalprobe ([demo.md](demo.md)).
9. **Mit Prof. Nanopoulos klären:** Dauer und Termin der Präsentation, beides steht in keiner Unterlage. Ein zweites Gespräch ist erwünscht, sinnvoll mit den ersten Ergebnissen.

Die Schritte 2 bis 4 erst nach Freigabe im Team.
