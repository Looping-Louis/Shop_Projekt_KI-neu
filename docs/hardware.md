# Hardwarevergleich und Zeitlimits

Wie schnell und wie zuverlässig läuft derselbe Agent mit demselben lokalen Sprachmodell auf verschiedenen Rechnern? Stand: 25.12.2026. Vorbereitet und mit simuliertem Modell geprüft, **gemessen ist noch nichts**.

Das ist keine siebte Forschungsfrage. Der Vergleich ergänzt Reflexion und Business-Bezug und ist von [V1 bis V6](versuchsplan.md) getrennt: eigene Reihe, eigener Ordner, eigene Auswertung. Seine Läufe gehen nie in V1 bis V6 ein.

| Art der Aussage | Wo sie steht |
|---|---|
| Erfahrungen aus der Entwicklung und daraus abgeleitete Verbesserungen | [vorstudien.md](vorstudien.md#zeitlimits-auf-langsameren-rechnern) |
| Automatisch geprüfte Fehlerbehandlung | [Zeitlimits](#zeitlimits), Tests in [test_agent.py](../tests/test_agent.py) und [test_messreihen.py](../tests/test_messreihen.py) |
| Ergebnisse von V1 bis V6 | stehen aus, [versuchsplan.md](versuchsplan.md) |
| Ergebnisse des Hardwarevergleichs | stehen aus, [Ergebnisse](#ergebnisse) |

## Aufbau

| Größe | Wert |
|---|---|
| Modell | `qwen3.5:9b`, auf allen Rechnern gleiche Kennung und Quantisierung |
| Aufträge | die neun aus [testsatz_teilmenge.json](../testsatz_teilmenge.json). Sie decken alle vier Auftragsarten ab und standen vorher fest |
| Einstellungen | wie `v1-qwen`: Variante B, `model+code`, lokaler Katalog, Temperatur 0, Seed 7, Kontext 16.384 Token, 600 s je Anfrage |
| Reihenfolge | rundenweise: alle neun Aufträge einmal, dann die nächste Runde |
| Start | Modell entladen und neu laden. Die Ladezeit wird gemessen und zählt nicht zu einem Auftrag |
| Tempoprobe | vor jeder Runde derselbe Text direkt an Ollama. Ergibt Lesen und Schreiben in Token/s und zeigt, ob ein Rechner im Lauf der Zeit langsamer wird |
| Zeitgrenze | fünf Stunden je Rechner. Laden, Tempoproben, Warten nach Zeitlimits und Fortsetzungen zählen mit, Pausen zwischen zwei Starts nicht |

**Zwischenspeicher.** Ollama behält den Anfang der letzten Eingabe. Wiederholungen können deshalb schneller sein als der erste Lauf. Weil Aufträge und Reihenfolge überall gleich sind, trifft das alle Rechner, die Runden bleiben einzeln auswertbar.

### Kalibrierung und Rundenzahl

Die Kalibrierung `hw-kalibrierung` ist **eine vollständige Runde** mit denselben neun Aufträgen. Zwei Aufträge wären zu wenig: In den Läufen der Entwicklungsphase dauerte der längste Auftrag der Teilmenge etwa dreimal so lange wie der kürzeste, und für T14 gibt es auf dem heutigen Stand gar keine Zeit.

- **Sie zählt nie zum Vergleich.** Sonst hinge die Rundenzahl von Läufen ab, die danach selbst ausgewertet werden.
- **Sie läuft auf allen Rechnern.** Welcher der langsamste ist, zeigt sich dabei und wird nicht angenommen.
- **Regel, vorab festgelegt:** die größte ganze Zahl von 1 bis 5 Runden, die auf dem langsamsten Rechner höchstens 4,5 Stunden braucht. Grundlage ist die gesamte Messzeit der Kalibrierung samt Laden und Tempoprobe. Die Trefferquote spielt keine Rolle.
- **Reserve:** Zwischen 4,5 und 5 Stunden bleibt eine halbe Stunde. Ob das reicht, ist nicht sicher, denn eine einzelne Runde zeigt nicht, wie stark die Zeiten schwanken. Deshalb gibt es zusätzlich die harte Zeitgrenze.
- **Zeitgrenze der Kalibrierung:** 2,25 Stunden. Dauert eine Runde länger, passt eine zweite ohnehin nicht in 4,5 Stunden.

| Messzeit einer Runde auf dem langsamsten Rechner | Runden | Läufe je Rechner |
|---|---|---|
| bis 54 min | 5 | 45 |
| bis 67 min | 4 | 36 |
| bis 90 min | 3 | 27 |
| bis 135 min | 2 | 18 |
| länger | 1 | 9 |

Auf dem MacBook Air M4 rechnen wir mit etwa 20 Minuten je Runde. Das ist ein Planungswert aus der Entwicklungsphase und kein Ergebnis. Für die beiden anderen Rechner gibt es keinen.

### Was gleich sein muss

| Was | Prüfung |
|---|---|
| Code, Aufträge, Katalog, Messsteuerung, Rundenzahl | Commit in jedem Protokoll, bei Abweichung hält das Skript an |
| `mcp`, `openai`, Ollama, Kennung des Modells, Quantisierung, Kontext, alle Einstellungen | ebenso |
| Python | darf in der Unterversion abweichen, weil es nicht jede für jedes System gibt. Die Auswertung weist darauf hin |
| Rechner, Betriebssystem, Backend | unterscheidet sich absichtlich |

Verglichen wird mit allen Läufen, die im Repository liegen. Die Ergebnisse des ersten Rechners deshalb committen und auf den anderen holen, bevor dort `hw` startet.

## Durchführen

### 1. Einrichten, je Rechner einmal

**macOS**

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests
ollama pull qwen3.5:9b
```

**Windows (PowerShell)**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -s tests
ollama pull qwen3.5:9b
```

- Auf allen Rechnern derselbe Commit und dieselbe Ollama-Version (`ollama --version`). `ollama list` muss überall dieselbe ID für `qwen3.5:9b` zeigen.
- **Die Tests müssen auf jedem Rechner bestehen.** Unter Windows ist das Projekt bisher nie gelaufen.
- Auf dem Firmenlaptop vorher klären, ob Ollama und mehrere Stunden unter Volllast erlaubt sind.

### 2. Ollama starten, eigenes Terminal

Eine laufende Ollama-App vorher beenden, sonst gelten die Einstellungen nicht.

```sh
OLLAMA_CONTEXT_LENGTH=16384 OLLAMA_KEEP_ALIVE=60m ollama serve
```

```powershell
$env:OLLAMA_CONTEXT_LENGTH = "16384"; $env:OLLAMA_KEEP_ALIVE = "60m"; ollama serve
```

### 3. Hardware prüfen, vor jeder Messung

Ab hier sind die Befehle auf allen Rechnern gleich. Unter Windows steht `.venv\Scripts\python` statt `.venv/bin/python`.

```sh
.venv/bin/python scripts/messreihen.py hardware          # nur anzeigen, lädt nichts
.venv/bin/python scripts/messreihen.py hardware --load   # Modell laden, Verteilung zeigen, speichern
```

`--load` lädt das Modell, stellt ihm aber keine Frage. Darunter steht zum Vergleich die Ausgabe von `ollama ps`. Alles landet in `ergebnisse/hardware/<Rechner>/hardware.json`. Fehlt eine Angabe, steht „unbekannt“ da und am Ende eine Zeile „NICHT ERKANNT“.

| Angabe | Gegenprobe macOS | Gegenprobe Windows |
|---|---|---|
| Prozessor, Kerne, Arbeitsspeicher | Apfelmenü → Über diesen Mac | Task-Manager → Leistung |
| Grafik und Grafikspeicher | Chip, gemeinsamer Speicher | Task-Manager → Leistung → GPU, bei NVIDIA `nvidia-smi` |
| Verteilung auf CPU und GPU | Zeile `ollama ps` in der Ausgabe | ebenso, dazu der belegte Speicher in `nvidia-smi` |
| Backend (nur abgeleitet) | Log `~/.ollama/logs/server.log` oder das Terminal mit `ollama serve` | Log `%LOCALAPPDATA%\Ollama\server.log` oder das Terminal |

Die Prüfung mit `nvidia-smi` ist wichtig: Für Windows gibt es einen [Fehlerbericht](https://github.com/ollama/ollama/issues/19996), nach dem Ollama „100 % GPU“ meldete, obwohl das Modell nicht in den Grafikspeicher passte.

### 4. Kalibrieren, je Rechner einmal

```sh
.venv/bin/python scripts/messreihen.py start hw-kalibrierung
```

Danach `ergebnisse/hardware/` von jedem Rechner committen und auf einem zusammenführen:

```sh
.venv/bin/python scripts/messreihen.py auswertung hw-kalibrierung
```

Der Befehl nennt die Rundenzahl nach der Regel. Sie kommt in [ergebnisse/hardware/runden.json](../ergebnisse/hardware/runden.json), zum Beispiel `{"runden": 4}`, wird committet und auf alle Rechner geholt. Das ändert weder den Codestand noch die Messsteuerung. Die Kalibrierung und V1 bis V6 bleiben also gültig.

### 5. Messen

```sh
.venv/bin/python scripts/messreihen.py start hw         # Ctrl+C unterbricht, derselbe Befehl setzt fort
.venv/bin/python scripts/messreihen.py auswertung hw
```

Netzteil anschließen, gleiches Energieprofil wie bei der Kalibrierung, andere Programme schließen. Den Ruhezustand verhindert das Skript, solange es läuft.

## Was protokolliert wird

Jedes Laufprotokoll enthält die Hardware und die Verteilung des Modells nach diesem Lauf. Eine Änderung während der Reihe fällt dadurch auf und wird gemeldet. Neben den Protokollen liegt `verlauf.json` mit verbrauchter Messzeit, Ladezeiten und Tempoproben.

- **Verteilung ist nicht Auslastung.** „100 % GPU“ heißt: Das Modell liegt ganz im Speicher, den die GPU nutzt. Wie stark GPU und CPU arbeiten, messen wir nicht. Am Mac ginge das nur mit Administratorrechten, und die Werte wären zwischen den Systemen nicht vergleichbar.
- **Quelle der Verteilung** sind `size` und `size_vram` aus der [Ollama-Schnittstelle](https://docs.ollama.com/api/ps). Wie `ollama ps` daraus Prozente bildet, ist nicht dokumentiert, deshalb der Vergleich in Schritt 3.
- **Gemeinsamer Speicher.** Bei Apple Silicon nutzen CPU und GPU denselben Arbeitsspeicher. „Grafikspeicher“ steht dort nicht als eigene Größe.
- **Ollama auf einem anderen Rechner.** Zeigt `LLM_BASE_URL` woandershin, steht „anderer Rechner, Hardware unbekannt“ im Protokoll. Einen Tunnel über `localhost` erkennt das Programm nicht.
- **Datenschutz.** Kein Rechnername, kein Benutzername, keine Seriennummer. Die Kennung entsteht aus Prozessor, Grafikkarte und Speichergröße. Zwei gleich ausgestattete Rechner hätten dieselbe.

## Auswertung

Jeder Lauf hat genau einen Ausgang: richtig empfohlen, Unerfüllbarkeit richtig erkannt, falsches Ergebnis, Zeitlimit, anderer technischer Fehler oder abgebrochen. Was fehlt, steht als „nicht ausgeführt“ da.

| Kennzahl | Berechnung |
|---|---|
| Gesamterfolg | richtig von allen durchgeführten Läufen |
| Empfehlungsqualität | richtig von allen abgeschlossenen Läufen |
| Technische Zuverlässigkeit | abgeschlossen von allen durchgeführten Läufen |
| Entscheidung richtig, Begründung vollständig | trennt im Modus `code`, ob erst die Begründung gescheitert ist |
| Dauer | nur abgeschlossene Läufe: Mittel, Median, Spanne, Standardabweichung. Zeit in gescheiterten Läufen steht getrennt |
| Geschwindigkeitsfaktor | je Auftrag das Verhältnis der Mediane, daraus der Median. Ein Auftrag zählt nur, wenn er auf beiden Rechnern in jedem gemeinsamen Lauf abgeschlossen ist |

**Unvollständige Reihen** stehen mit „Unvollständig: … hat x von y Läufen durchgeführt“ ganz oben. Der Geschwindigkeitsfaktor und die Tabelle „Ausgang der gemeinsamen Läufe“ nutzen dann nur Läufe, die auf allen Rechnern durchgeführt wurden. Von der Zeitgrenze abgebrochene Läufe zählen zu keiner Quote.

**Vorsicht beim Faktor:** Fallen Aufträge durch Zeitlimits weg, sind das eher die langen. Der langsame Rechner sieht dann besser aus, als er ist. Die Zahl der verglichenen Aufträge steht deshalb dabei.

## Zeitlimits

Ziel ist ein Agent, der ohne Zeitlimit durchläuft. Die Grenzen sind nicht so gewählt, dass Fehler auftreten sollen. Treten in den Messreihen keine auf, ist auch das ein Ergebnis. Es heißt aber nicht, dass sie unter anderen Bedingungen ausgeschlossen sind.

| Grenze | Wert | Folge |
|---|---|---|
| Antwort des Modells | 600 s in den Messreihen, 180 s sonst | Zeitlimit, zählt als durchgeführter Lauf |
| Verbindungsaufbau zum Modell | 10 s | Ausfall, zählt nicht. Die Reihe hält an |
| Länge einer Antwort | 2.048 Token | Endlosschleifen enden, bevor das Zeitlimit greift, sofern der Rechner schneller als etwa 3,4 Token/s schreibt |
| Antwort des Shops | 120 s | Ausfall, zählt nicht |

600 s gelten auf allen Rechnern. Ein Zeitlimit wird **nicht wiederholt**, sonst blieben nur die guten Läufe übrig.

**Was geprüft ist** (automatisierte Tests mit einem echten, langsamen HTTP-Server statt eines Modells):

- Ein Zeitlimit beim Verstehen, Abrufen, im zweiten Versuch oder beim Begründen ergibt ein vollständiges Protokoll mit Art und Dauer der abgelaufenen Anfrage. Die erste Wahl des Modells bleibt erhalten.
- Steht im Modus `code` das Angebot schon fest und scheitert erst die Begründung, bleibt die Entscheidung im Feld `decision`. Der Auftrag gilt trotzdem nicht als abgeschlossen.
- Der nächste Auftrag läuft normal weiter.
- Nach einem Zeitlimit entlädt das Skript das Modell und lädt es neu, bevor der nächste Lauf beginnt. Das Entladen gelingt erst, wenn keine alte Anfrage mehr läuft. Beide Schritte sind begrenzt und zählen zur Zeitgrenze. Gelingt es nicht, hält die Reihe an.

**Offen:** Ob Ollama eine abgebrochene Anfrage sofort beendet, ist nicht mit dem echten Programm geprüft. Das Neuladen macht die Messung davon unabhängig.

## Warum sich die Rechner unterscheiden können

Die drei Rechner unterscheiden sich in vielem zugleich. Der Vergleich kann deshalb zeigen, **dass** und **wie stark** sie sich unterscheiden, aber keine einzelne Ursache beweisen.

| Aussage | Status |
|---|---|
| Die Zeit steckt fast ganz im Sprachmodell | **nachgewiesen** für den M4: In den [Demo-Aufzeichnungen](../demo/aufzeichnungen) brauchten alle MCP-Aufrufe zusammen höchstens 0,07 s je Lauf, die Läufe 21 bis 74 s |
| Liegt das Modell nur teilweise im Grafikspeicher, wird es langsamer | **plausibel.** Ollama rät, [Auslagerung auf die CPU zu vermeiden](https://docs.ollama.com/context-length). Prüfbar an der protokollierten Verteilung |
| Beim Schreiben begrenzt die Speicherbandbreite das Tempo, beim Lesen eher die Rechenleistung | **plausibel**, für GPUs [beschrieben](https://arxiv.org/pdf/2308.16369). Die Tempoprobe misst beides getrennt |
| Die Bandbreiten liegen weit auseinander: [120 GB/s](https://support.apple.com/en-us/122209) beim MacBook Air M4, [rund 736 GB/s](https://www.techpowerup.com/gpu-specs/details.c4182) bei der RTX 4080 Super | Datenblatt, nicht gemessen |
| Lüfterloses Gehäuse, Drosselung | **plausibel**, wenn das Tempo der Proben von Runde zu Runde sinkt. Temperaturen messen wir nicht |
| Backend (Metal, CUDA, CPU) und Treiber | **nicht trennbar**, sie wechseln mit der Hardware |
| Energieprofil, Hintergrundprogramme, Virenscanner | **nicht überprüfbar.** Nur Stromversorgung und Energieprofil stehen im Protokoll |

„Passt vollständig in den Grafikspeicher“ reicht als Erklärung nur, wenn die langsameren Rechner auslagern. Zeigt der M4 ebenfalls 100 % GPU und ist trotzdem langsamer, muss der Unterschied woanders herkommen. Dann ist die Bandbreite der naheliegende Kandidat: Das Verhältnis der Schreibgeschwindigkeiten lässt sich mit dem der Datenblätter vergleichen. Eine Übereinstimmung stützt die Erklärung, beweist sie aber nicht.

## Ergebnisse

Noch keine. Nach der Messung kommen die Tabellen aus `auswertung hw` hierher.

| Rechner | Verteilung des Modells | Schreiben in Token/s | Median je Auftrag | Zeitlimits | Gesamterfolg |
|---|---|---|---|---|---|
| offen | offen | offen | offen | offen | offen |

## Grenzen

- Drei Rechner sind Einzelfälle und stehen nicht für Geräteklassen.
- Ein Modell, ein kleiner Katalog, neun Aufträge.
- Gleiche Einstellungen garantieren auf anderer Hardware nicht dieselben Antworten. Unterschiede in der Qualität darf man deshalb nicht allein der Geschwindigkeit zuschreiben.
- Ein Commit ändert die Hardware nicht: Treiber und Betriebssystem sind nur so genau festgehalten, wie das System sie nennt.
- Wird der Rechner mitten in einem Lauf ausgeschaltet, fehlt in `verlauf.json` die Zeit seit dem letzten Lauf.
