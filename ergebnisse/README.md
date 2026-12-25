# Messergebnisse

Laufprotokolle der Versuchsreihen V1 bis V6, ein Ordner je Modell und Reihe, zum Beispiel `qwen3.5-9b/v1-qwen`. Die Ordner legt [scripts/messreihen.py](../scripts/messreihen.py) beim Start an. Stand 25.12.2026: noch keine Läufe.

- **Nur Messreihen.** Proben gehören nach `laeufe/`, Vorstudien stehen in [docs/vorstudien.md](../docs/vorstudien.md).
- **Protokolle nicht ändern, umbenennen oder einzeln löschen.** Auch falsche Ergebnisse und Ausfälle bleiben liegen.
- **Committen**, sobald eine Reihe fertig ist. Das ändert den protokollierten Codestand nicht. Logs (`*.log`) bleiben außen vor.
- Protokolle enthalten Auftrag, Shopdaten, Antworten und Versionen, aber keinen Schlüssel.

Aufbau und Befehle: [docs/versuchsplan.md](../docs/versuchsplan.md). Felder der Protokolle: [docs/agent.md](../docs/agent.md#testreihen-und-laufprotokoll).
