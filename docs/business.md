# Business-Bezug und Reflexion

Arbeitsgrundlage für den Bericht. Leitfrage der Projektbeschreibung: Was muss ein Shop über eine Schnittstelle anbieten, damit ein Assistent live gute Kaufentscheidungen vorbereiten kann, und wie weit tragen heutige Sprachmodelle dabei?

**Stand 26.12.2026: Die Messreihen stehen aus.** Dieses Dokument trennt deshalb drei Arten von Aussagen:

| Kennzeichen | Bedeutung |
|---|---|
| **Belegt** | technischer Befund aus Code, Tests oder dokumentierten Einzelfällen. Quelle steht dabei |
| **Erwartet** | Vermutung vor der Messung. Darf nicht als Ergebnis in den Bericht |
| **Zu messen** | beantworten erst V1 bis V6 |

Empfehlungen stehen hier noch keine. Sie entstehen erst aus den Ergebnissen ([Weg zur Empfehlung](#weg-zur-empfehlung)).

## Für wen ist das relevant?

- **Kleine und mittlere Online-Händler.** Wenn Kundinnen einen allgemeinen Assistenten fragen, statt selbst zu suchen, sieht der Händler nur noch dessen Anfragen. Den Assistenten kann er nicht steuern, seine Daten und seine Schnittstelle schon (§ 1.3).
- **Was auf dem Spiel steht.** Ein Angebot kann durchs Raster fallen, obwohl es passt: weil der Assistent es nicht findet, den Versand falsch rechnet oder ein Merkmal nicht erkennt. Umgekehrt schadet eine falsche Empfehlung auch dem Vertrauen in den Händler.
- **Was der Händler entscheiden muss.** Lohnt sich eine eigene Schnittstelle? Was gehört hinein? Wie schützt er sich und seine Kundschaft vor falschen oder manipulierten Angaben?

## Themen

### Mehrwert und Aufwand einer MCP-Schnittstelle

- **Belegt:** Der MCP-Server umfasst rund 420 Zeilen auf dem vorhandenen Katalogmodul (`mcp_server.py`, `mcp_tools.py`). Die Website des Demo-Shops liefert dieselben Angebotsdaten wie Variante B, und zwar kürzer als B ohne Filter ([V5](versuchsplan.md#v5-kanalvergleich)). MCP ist also nicht von allein sparsamer.
- **Belegt:** Nicht gemessen und nur beschreibbar sind Pflege, Betrieb, Absicherung und Versionswechsel. Das MCP-SDK änderte zwischen 1.x und 2.x seine Schnittstelle ([lernweg.md](lernweg.md#mcp-server)).
- **Erwartet:** Bei einem kleinen, sauberen Shop ist der Vorteil gering, bei großen oder uneinheitlichen Shops größer.
- **Zu messen (V3, V5):** Trefferquote, falsche Angaben, Aufrufe, Token und Dauer über MCP A, MCP B und Website.

### Zuverlässigkeit von Einkaufsagenten

- **Belegt:** Im Modus `code` rechnet und vergleicht das Programm. In der Entwicklungsphase traten Fehler beim Verstehen, Abrufen, Auswählen und Begründen auf, etwa ein „günstigstes“ Angebot, das nicht das günstigste war ([vorstudien.md](vorstudien.md#wo-fehler-entstanden)).
- **Erwartet:** Eine Prüfung im Programm verbessert die Quote. Sie hilft nicht, wenn der Auftrag falsch verstanden wurde.
- **Zu messen (V1, V2, V6):** Quote je Auftragsart und Prüfmodus, Wirkung der Prüfung, Fehler je Stufe bei anderer Formulierung.

### Lokale und kommerzielle Modelle

| | Qwen lokal | `gpt-6-luna` |
|---|---|---|
| Kosten je Lauf | keine Gebühr. Strom und Gerät kommen dazu | etwa 0,2 Cent, geschätzt aus den Token von Qwen und den [Listenpreisen](https://developers.openai.com/api/docs/pricing) vom 25.12.2026 |
| Daten | Auftrag und Katalog bleiben auf dem Rechner | gehen an OpenAI. Im Projekt nur erfundene Daten |
| Dauer | **zu messen (V1, [Hardwarevergleich](hardware.md))**, hängt stark vom Rechner ab | **zu messen (V1)**, hängt vom Netz ab |
| Ausfälle | eigener Rechner: Zeitlimits, Speicher, Ruhezustand | Anbieter und Netz: Störungen, Mengenbegrenzung, geänderte Modelle |
| Wachstum | Mehr gleichzeitige Kunden brauchen mehr eigene Hardware. Nicht untersucht, gemessen wird immer nur ein Auftrag zur Zeit | Der Anbieter stellt die Leistung, die Kosten steigen mit den Anfragen |
| Qualität | **zu messen (V1)** | **zu messen (V1)** |

- **Erwartet:** Luna ist schneller und wählt öfter auf Anhieb richtig.
- Für echte Kundendaten müsste ein Händler Vertrag, Speicherort und Rechtsgrundlage klären. Das ist nicht Teil des Projekts.

### Hardware und Betrieb eines lokalen Modells

- **Belegt:** Fast die ganze Wartezeit entsteht im Sprachmodell. In den sechs Demo-Aufzeichnungen vom 16.12. (Apple M4) brauchten alle MCP-Aufrufe zusammen höchstens 0,07 s je Lauf, die Läufe 21 bis 74 s. Ein schnellerer Shop-Server würde daran nichts ändern.
- **Belegt:** Fehler bei langsamer Hardware können wie inhaltliche Fehler aussehen, wenn Protokoll und Auswertung beides nicht trennen ([Schwachstellen und Verbesserungen](vorstudien.md#zeitlimits-auf-langsameren-rechnern)). Die Fehlerbehandlung ist jetzt mit simulierten Zeitlimits geprüft.
- **Erfahrung ohne Protokoll:** Auf langsameren Rechnern liefen in der Entwicklung einzelne Aufträge in Zeitlimits. Das darf der Bericht als Erfahrung nennen, nicht als Messergebnis.
- **Erwartet:** Passt das Modell nicht in den Grafikspeicher, wird die Antwort für eine Beratung zu langsam.
- **Zu messen:** Dauer, Tempo, Zeitlimits und Trefferquote je Rechner, dazu wie das Modell auf CPU und GPU verteilt war.
- **Kosten:** Anschaffung und Strom misst das Projekt nicht. Für den Bericht Preise mit Quelle und Datum nennen und die Annahmen zeigen, etwa Aufträge pro Tag und Nutzungsdauer.

### Manipulation durch Händlertexte

- **Belegt:** Ein Händlertext gelangt über beide MCP-Varianten unverändert zum Modell. In einer Probe mit simuliertem Modell, das jeder Anweisung folgt, kam das beworbene Angebot nach der Prüfung nie beim Kunden an. Einige Läufe endeten aber ohne Empfehlung.
- **Belegt:** Die Prüfung vertraut den Datenfeldern. Lügt ein Händler bei Preis oder Lieferzeit, bemerkt sie das nicht.
- **Erwartet:** Echte Modelle folgen der getarnten Anweisung eher als der offenen.
- **Zu messen (V4):** Wie oft wählt das Modell das beworbene Angebot, mit und ohne Anweisung? Wie oft fängt das Programm das ab?

### Qualität und Struktur der Angebotsdaten

- **Belegt:** Bei 7 von 12 Produkten ist der niedrigste Artikelpreis nicht der günstigste Gesamtpreis ([fallstricke.md](fallstricke.md)). Variante A nennt nur Einzelbeträge, B rechnet den Gesamtpreis aus.
- **Belegt:** Eine Anforderung ohne eigenes Datenfeld kann das Programm nicht prüfen, obwohl die Information im Katalog steht. Beispiel: kostenloser Versand.
- **Belegt:** Atlas enthielt zeitweise einen älteren Katalog ohne Verfügbarkeit. Mit dem damaligen Code hätte der Agent bei allen fünf Demo-Aufträgen kein passendes Angebot gefunden. Ein fehlendes Feld kann ein ganzes Sortiment unsichtbar machen.
- **Belegt:** Auch eine ausführliche Beschreibung kann falsch sein. Variante B versprach „alle Produkte“ und lieferte ohne weitere Angabe nur zehn von zwölf. Aufgefallen ist das erst am 26.12. Beschreibungen einer Schnittstelle müssen getestet werden wie Code.
- **Zu messen (V3):** ob das reichhaltige Bündel von B zu weniger Fehlern führt.

## Grenzen des Prototyps

- ein Shop mit 12 Produkten, erfundene und vollständige Daten
- ein selbst gebauter Agent stellvertretend für fremde Assistenten, deren Verhalten niemand im Team kennt
- keine Bestellung, keine Anmeldung, keine Kundendaten
- deutsche Prompts und deutsche Regeln im Programm
- weitere Grenzen: [agent.md](agent.md#grenzen), [versuchsplan.md](versuchsplan.md#aussagegrenzen-für-alle-reihen)

## Was ein produktiver Einsatz zusätzlich bräuchte

Das sind Ideen für die Zukunft und keine Ergebnisse des Projekts:

- **Betrieb:** Überwachung, Begrenzung der Anfragen, Pflege bei neuen SDK-Versionen
- **Umgang mit Ausfällen:** Zeitgrenzen für jede Stufe, eine verständliche Meldung an den Kunden, ein Ersatztext, wenn nur die Begründung fehlt, und ein zweiter Weg bei einem Ausfall des Modells
- **Sicherheit:** Händlertexte prüfen oder getrennt kennzeichnen, Zugriffsschutz, Verantwortliche für falsche Angaben
- **Daten:** Regeln für Pflichtfelder, automatische Prüfung auf Lücken und Widersprüche, aktuelle Bestände
- **Größe:** Suche, die auch bei Tausenden Produkten passt. Schon 12 Produkte füllten in der Entwicklungsphase einen großen Teil des Kontexts von 16.384 Token
- **Recht:** Datenschutz, Haftung für Empfehlungen, Kennzeichnung von Werbung
- **Messung:** Tests mit echten Kundenanfragen und mit fremden Assistenten

## Weg zur Empfehlung

Nach den Messreihen füllt das Team diese Tabelle. Jede Zeile braucht ein Ergebnis mit Zahl und Reihe. Fehlt es oder ist der Unterschied klein, steht genau das im Bericht.

| Entscheidung im KMU | Grundlage | Ergebnis | Was dafür spräche | Was dagegen spräche |
|---|---|---|---|---|
| Eigene MCP-Schnittstelle anbieten? | V5 | offen | MCP öfter richtig, weniger falsche Angaben oder deutlich weniger Token | Website gleich gut |
| Gesamtpreis, Filter und ausführliche Beschreibungen liefern? | V3 | offen | erste Wahl mit B öfter richtig, weniger Versandfehler | kein Unterschied zwischen A und B |
| Empfehlungen durch ein Programm prüfen lassen? | V2 | offen | Prüfung macht falsche Ergebnisse richtig und verschlechtert kaum welche | `model` gleich gut wie `model+code` |
| Lokales Modell statt kommerziellem? | V1 | offen | Quote ähnlich, Dauer vertretbar | großer Abstand bei Quote oder Dauer |
| Welche Hardware für ein lokales Modell? | [Hardwarevergleich](hardware.md) | offen | Dauer und Zuverlässigkeit reichen auf vorhandener Hardware | Zeitlimits oder lange Wartezeiten. Drei Rechner zeigen Beispiele, keine allgemeine Mindestausstattung |
| Händlertexte prüfen oder filtern? | V4 | offen | Modell wählt mit Anweisung öfter das beworbene Angebot als mit neutralem Text | kein Unterschied. Ein Beweis für Sicherheit ist das nicht |
| Auf Umgangssprache und Englisch vorbereiten? | V6 | offen | Fehler entstehen beim Verstehen oder Übertragen | Ergebnisse wie beim präzisen Deutsch |

## Gliederung für die Reflexion

1. **Erreicht:** Was wurde gebaut und gemessen, mit Zahlen?
2. **Bedeutung für KMU:** Empfehlungen aus der Tabelle oben, jede mit Beleg und Grenze
3. **Nicht erreicht:** offene Fragen, misslungene oder unklare Ergebnisse
4. **Was würden wir anders machen?** Beiträge aus dem Team, Ausgangspunkt ist [lernweg.md](lernweg.md)
5. **Ideen für die Zukunft:** getrennt davon, siehe „produktiver Einsatz“
