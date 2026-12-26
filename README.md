# Shopping Agent

DHBW-Projekt: Was muss ein Online-Shop über eine Schnittstelle anbieten, damit ein KI-Assistent gute Kaufentscheidungen vorbereiten kann? Der Shop zeigt Powerbanks mit Angeboten mehrerer Händler. Ein [MCP-Server](#mcp-server) bietet dieselben Daten einem KI-Agenten über lesende Tools an, in zwei Varianten für die Untersuchung. Der [KI-Einkaufsagent](#ki-einkaufsagent) nimmt einen frei formulierten Auftrag entgegen, fragt den Shop über MCP ab und begründet seine Empfehlung.

**Einstieg:** [Projektstand](docs/projektstand.md) zeigt, was fertig ist und was fehlt, [Entscheidungen](docs/entscheidungen.md) erklärt, warum das Projekt so gebaut ist, und [Präsentation](docs/demo.md) führt durch die Demo.

| Ordner oder Datei | Inhalt |
|---|---|
| `app.py`, `templates/`, `static/` | Website des Shops |
| `catalog.py` | Katalog lesen, für Website und MCP-Server |
| `mcp_server.py`, `mcp_tools.py` | MCP-Schnittstelle in zwei Varianten |
| `agent.py`, `agent_policy.py`, `agent_llm.py`, `agent_web.py` | Einkaufsagent: Ablauf, Vorgaben, Sprachmodell, Web-Kanal |
| `agent_trace.py` | Detailansicht: Textstellen, Herkunft der Vorgaben, Rechnung |
| `systeminfo.py` | Hardware und Verteilung des Modells auf CPU und GPU |
| `testsatz*.json` | Aufträge für die Messreihen |
| `scripts/` | Messreihen, Auswertung, Kurzcheck, MCP-Testclient |
| `ergebnisse/` | Protokolle der Messreihen |
| `demo/` | Aufträge und Aufzeichnungen für die Vorführung |
| `tests/` | automatisierte Tests und Kataloge |
| `docs/` | [Dokumentation](#dokumentation) |

## Lokal mit Demodaten starten

Im Projektverzeichnis mit Python ab Version 3.10 ausführen.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export CATALOG_SOURCE=json        # synthetische Demodaten
.venv/bin/python -m flask --app app run --port 5001
```

Unter Windows heißt der Interpreter `.venv\Scripts\python`, und die Variable wird in PowerShell mit `$env:CATALOG_SOURCE = "json"` gesetzt.

Der Shop läuft dann unter [http://127.0.0.1:5001/](http://127.0.0.1:5001/). Port 5000 ist unter macOS oft durch AirPlay belegt.

## Datenquelle

Website und MCP-Server lesen über [catalog.py](catalog.py) bei jeder Anfrage neu. Der Agent bekommt seine Daten nur über die MCP-Tools oder, für den Kanalvergleich, von der Website ([Datenwege](docs/projektstand.md#datenwege)). Woher gelesen wird, legt `CATALOG_SOURCE` fest:

| `CATALOG_SOURCE` | Quelle | Weitere Variablen |
|---|---|---|
| `mongodb` (Standard, so läuft Render) | MongoDB Atlas | `MONGODB_URI`, optional `MONGODB_DATABASE`, `MONGODB_COLLECTION` |
| `json` (Tests und lokale Demo) | [Synthetischer Demokatalog](tests/fixtures/demo_catalog.json) | optional `CATALOG_PATH` |

Website und MCP-Server müssen mit derselben Einstellung laufen, sonst sehen sie unterschiedliche Daten. [scripts/demo_check.py](scripts/demo_check.py) vergleicht beide für alle Produkte, lokal und mit `MCP_URL`/`SHOP_URL` auch auf Render. Eine Vorlage steht in [.env.example](.env.example). Zugangsdaten gehören nie ins Repo: `.env` steht in `.gitignore`, und die Anwendungen lesen `.env` nicht selbst ein.

## Katalogformat

Der Katalog ist ein Dokument mit der Liste `products`, jedes Produkt hat eine Liste `offers`. Den Live-Katalog bearbeitet ihr direkt in MongoDB Atlas, Änderungen wirken bei der nächsten Abfrage.

- Produkt- und Angebots-IDs sind jeweils im gesamten Katalog eindeutig und stabil. Sie beginnen mit einem Buchstaben oder einer Ziffer und dürfen ASCII-Buchstaben, Ziffern, Bindestriche und Unterstriche enthalten.
- Gemeinsame Eigenschaften stehen in `attributes` am Produkt, angebotsspezifische Eigenschaften in `attributes` am Angebot. Werte können Texte, Zahlen, Wahrheitswerte oder `null` sein. In der Übersicht erscheinen die ersten drei Produktmerkmale in Dateireihenfolge.
- `price_cents` und `shipping_cents` sind ganze Eurocentbeträge. Der Wert `0` in `shipping_cents` steht für kostenlosen Versand. Bei fehlenden Werten das Feld weglassen oder `null` eintragen. Ein Gesamtpreis ist nur berechenbar, wenn beide Beträge vorhanden sind.
- `delivery_workdays` gibt die Lieferzeit in ganzen Werktagen an. `seller_rating` ist eine Zahl von 0 bis 5.
- `availability` ist `in_stock` (lieferbar) oder `out_of_stock` (ausverkauft). Fehlt die Angabe, gilt eine vorhandene Lieferzeit als Hinweis auf Lieferbarkeit.
- Einen Gesamtpreis bitte **nicht** eintragen. Er wird aus Preis und Versand berechnet und könnte sonst davon abweichen.

Die mitgelieferten Daten sind synthetisch, auch die Händlernamen. Ihre Stolperstellen beschreibt [docs/fallstricke.md](docs/fallstricke.md).

### Demokatalog nach Atlas übernehmen

[tests/fixtures/demo_catalog.json](tests/fixtures/demo_catalog.json) ist die geprüfte Vorlage für das Atlas-Dokument (Stand 16.12.2026: 12 Produkte, 42 Angebote, fiktive Händler). Ersetzt den Inhalt des vorhandenen Dokuments und behaltet seine `_id`, legt also kein zweites Dokument an: `catalog.py` liest das erste Dokument mit `products`. In mongosh im Projektverzeichnis:

```js
use Nanopoulus_Projekt
db.Thema1.countDocuments({products: {$exists: true}})        // muss 1 sein
db.Thema1.replaceOne({products: {$exists: true}},
                     JSON.parse(fs.readFileSync("tests/fixtures/demo_catalog.json", "utf8")))
```

`replaceOne` behält die `_id` des gefundenen Dokuments. Im Atlas Data Explorer geht dasselbe über „Edit Document“: alles außer `_id` durch den Dateiinhalt ersetzen. Danach prüft der Kurzcheck Render gegen Render, nur lesend:

```sh
MCP_URL=https://projekt-nano-powerbank-mcp.onrender.com/mcp SHOP_URL=https://shop-projekt-ki.onrender.com \
  .venv/bin/python scripts/demo_check.py --no-model
```

Er muss 12 Produkte und 42 Angebote melden. Zuletzt geprüft am 16.12.2026.

```json
{
  "products": [
    {
      "id": "produkt-01",
      "name": "Produktname",
      "description": "Kurze Beschreibung des Produkts.",
      "attributes": {"Gemeinsames Merkmal": "Wert"},
      "offers": [
        {
          "id": "angebot-01",
          "seller": "Händler A",
          "price_cents": 4990,
          "shipping_cents": 1000,
          "delivery_workdays": 3,
          "availability": "in_stock",
          "seller_rating": 4.7,
          "attributes": {"Angebotsmerkmal": "Wert A"}
        },
        {
          "id": "angebot-02",
          "seller": "Händler B",
          "price_cents": 5490,
          "shipping_cents": 0,
          "delivery_workdays": 1,
          "availability": "out_of_stock",
          "seller_rating": 4.5,
          "attributes": {"Angebotsmerkmal": "Wert B"}
        }
      ]
    }
  ]
}
```

## Katalogmodul

`catalog.products` enthält die Produkte nach ID. `catalog.offers_for(product_id)` liefert die Angebote nach Gesamtpreis aufsteigend. Angebote mit unbekanntem Gesamtpreis folgen am Ende. `offer.total_cents` und `catalog.cheapest_total_cents(product_id)` (nur lieferbare Angebote) geben den jeweiligen Centbetrag oder `None` zurück. `offer.delivery_days` ist die Lieferzeit als (min, max) Werktage, `offer.in_stock` ist `True`, `False` oder `None`.

## MCP-Server

[mcp_server.py](mcp_server.py) ist ein MCP-Server mit dem offiziellen Python-SDK (`mcp==2.3.0`, Klasse `MCPServer`). Er bietet ausschließlich lesende Tools an.

### Starten

```sh
export CATALOG_SOURCE=json                     # oder MONGODB_URI setzen
.venv/bin/python mcp_server.py --variant B     # stdio (Standard)
.venv/bin/python mcp_server.py --variant A --transport http --port 8000   # Streamable HTTP unter http://127.0.0.1:8000/mcp
```

Bei stdio wartet der Server still auf Nachrichten über stdin/stdout. Normalerweise startet ihn der Agent selbst als Unterprozess. Logs (Variante, Datenquelle) erscheinen auf stderr.

Einbinden in einen MCP-Client (übliches `mcpServers`-Format, Pfade anpassen):

```json
{
  "mcpServers": {
    "powerbank-shop": {
      "command": "/pfad/zum/repo/.venv/bin/python",
      "args": ["/pfad/zum/repo/mcp_server.py", "--variant", "A"],
      "env": {"CATALOG_SOURCE": "json"}
    }
  }
}
```

### Variante wählen

`--variant A|B` oder die Umgebungsvariable `MCP_VARIANT` (das CLI-Argument hat Vorrang, Standard ist `B`).

- **A „minimal“**: knappe Beschreibungen, Artikelpreis und Versand getrennt, kein Gesamtpreis, Angebote nach ID sortiert, keine Filter, knappe Fehlermeldungen.
- **B „reichhaltig“**: ausführliche Beschreibungen (inkl. Hinweis auf Versandkosten), `total_price_eur`, Angebote nach Gesamtpreis sortiert, Filter für Gesamtpreis, Lieferzeit, Verfügbarkeit und Händlerbewertung, Fehlermeldungen mit Lösungshinweis.

Die genaue Gegenüberstellung mit Hypothesen steht in [docs/mcp_varianten.md](docs/mcp_varianten.md).

### Tools

| Tool | Parameter | Liefert |
|---|---|---|
| `search_products` | `query` (leer = alle), `max_results` (1–50, Standard 50) | Kurzinfo je Treffer: `product_id`, `name`, `brand`, `description` (ohne Angebote) |
| `get_product_details` | `product_id` | Beschreibung, Kategorie, Merkmale (`attributes`, Einheit im Namen, z. B. `capacity_mah`) |
| `get_offers` | `product_id`; nur B zusätzlich: `max_total_price_eur`, `max_delivery_days`, `in_stock_only`, `min_seller_rating` (0–5) | Alle Angebote: `offer_id`, `seller`, `price_eur`, `shipping_eur`, `delivery_days_min`/`_max` (Werktage), `seller_rating` (0–5), `availability`, `attributes`. A nach `offer_id` sortiert. B zusätzlich: `total_price_eur`, nach Gesamtpreis sortiert, `offers_total`/`offers_returned`, ggf. `note` |

Alle Tools geben JSON zurück (`structured_content` und denselben Inhalt als Text). Bei unbekannter ID oder ungültigem Parameter kommt ein Tool-Ergebnis mit `is_error: true` und einer lesbaren Meldung zurück, kein Stacktrace.

### Manuell testen

Mit dem mitgelieferten Client, der den Server über stdio startet:

```sh
.venv/bin/python scripts/try_mcp_client.py --variant A                      # Tools und Schemas anzeigen
.venv/bin/python scripts/try_mcp_client.py --variant B get_offers '{"product_id": "PB-005"}'
.venv/bin/python scripts/try_mcp_client.py --variant B search_products '{"query": "Travel 20"}'
```

Oder im [MCP Inspector](https://github.com/modelcontextprotocol/inspector), der Node.js und `npx` braucht und eine Browser-Oberfläche öffnet:

```sh
CATALOG_SOURCE=json npx @modelcontextprotocol/inspector .venv/bin/python mcp_server.py --variant B
```

### Auf Render deployen

Für lokale Agenten, Demo und Messreihen nicht nötig. Ein deployter Server lohnt sich nur, wenn der Client woanders läuft. [render.yaml](render.yaml) enthält den Shop und als zweiten Web-Service `projekt-nano-powerbank-mcp`, erreichbar unter `https://projekt-nano-powerbank-mcp.onrender.com/mcp`.

- **Umgebungsvariablen**: `MCP_VARIANT` ist in `render.yaml` auf `B` gesetzt. `MONGODB_URI` fragt Render beim Anlegen ab (`sync: false`). Tragt denselben Wert wie beim Shop ein, damit beide Services dieselben Daten sehen.
- **`--host 0.0.0.0` ist Pflicht.** Mit dem Standard `127.0.0.1` ist der Server von außen nicht erreichbar. Außerdem schaltet das SDK dann einen DNS-Rebinding-Schutz ein, der nur `localhost` als Host-Header annimmt.
- **Kein Health-Check**: Weder `/` noch `/mcp` beantworten einen einfachen GET mit 200.
- **Free-Plan**: Nach etwa 15 Minuten ohne Anfragen fährt Render den Service herunter. Der erste Aufruf danach braucht rund eine Minute. MCP-Sitzungen liegen im Speicher und gehen dabei verloren.
- **Offen erreichbar**: Der Server hat keine Anmeldung. Das ist vertretbar, weil alle Tools nur lesen und der Katalog ohnehin im Shop öffentlich ist. Jeder mit der URL kann die Tools aber aufrufen.
- **Beide Varianten online**: Kopiert den Service-Block in `render.yaml`, z. B. mit dem Namen `projekt-nano-powerbank-mcp-a` und `MCP_VARIANT: A`. Jede Variante bekommt dann ihre eigene URL.

Den Agenten gegen den deployten Server laufen lassen (`--variant` muss zur Variante des Servers passen):

```sh
.venv/bin/python agent.py --mcp-url https://projekt-nano-powerbank-mcp.onrender.com/mcp --variant B "Nuvora Slim 10, höchstens 27 Euro"
```

Der Agent verlinkt dann auf den veröffentlichten [Shop auf Render](https://shop-projekt-ki.onrender.com). Eine andere Adresse setzt `--shop-url` oder `SHOP_URL`.

## KI-Einkaufsagent

[agent.py](agent.py) versteht einen Auftrag in natürlicher Sprache, ruft Produkte und Angebote über den MCP-Server ab und empfiehlt ein Angebot oder sagt klar, dass keines passt. Das Sprachmodell läuft lokal über [Ollama](https://ollama.com/), andere OpenAI-kompatible Anbieter lassen sich per Umgebungsvariable einstellen.

```sh
ollama pull qwen3.5:9b                                     # einmalig, 7,6 GB
OLLAMA_CONTEXT_LENGTH=16384 ollama serve                   # eigenes Terminal

export CATALOG_SOURCE=json
.venv/bin/python scripts/demo_check.py                     # ist alles bereit?
.venv/bin/python agent.py "Nuvora Slim 10, höchstens 27 Euro, in 4 Werktagen, der Preis ist am wichtigsten"
.venv/bin/python agent.py                                  # Dialog
.venv/bin/python agent.py --show-offers "..."              # zeigt zusätzlich, welche Angebote jedes get_offers lieferte
.venv/bin/python agent.py --details "..."                  # zeigt zusätzlich Textstelle und Herkunft jeder Vorgabe und die Rechnung
.venv/bin/python agent.py --replay demo/aufzeichnungen/preis.json --details       # dasselbe für einen gespeicherten Lauf
.venv/bin/python agent.py --orders demo/auftraege.json --runs-dir laeufe/probe   # mehrere Aufträge, Protokolle in laeufe/probe
.venv/bin/python scripts/auswertung.py laeufe/probe/*.json                      # Protokolle als Tabellen
.venv/bin/python scripts/messreihen.py status              # Messreihen V1 bis V6, siehe Versuchsplan
.venv/bin/python scripts/messreihen.py hardware            # Rechner und geladenes Modell anzeigen
```

Den MCP-Server startet der Agent selbst. Mit `--variant A|B` wählt man die Schnittstelle, mit `--mode code|model+code|model`, wer die Vorgaben prüft. Mit `--channel web --mode model` liest der Agent statt der MCP-Tools nur die Website ([Kanalvergleich](docs/versuchsplan.md#v5-kanalvergleich)).

Statt Ollama lässt sich OpenAI mit `gpt-6-luna` verwenden, das ist kostenpflichtig ([Konfiguration](docs/agent.md#openai-statt-ollama)).

## Tests

```sh
.venv/bin/python -m unittest discover -s tests -v
```

Die Tests setzen ihre Datenquelle selbst und laufen deshalb unabhängig davon, ob in der Shell `CATALOG_SOURCE` gesetzt ist. Sie brauchen weder Netz noch Sprachmodell.

| Datei | Prüft |
|---|---|
| [test_shop.py](tests/test_shop.py) | Website und Katalog, MongoDB durch eine Fake-Collection ersetzt |
| [test_mcp_server.py](tests/test_mcp_server.py) | beide Varianten über den In-Memory-Client des SDK, Sonderfälle mit eigenen Testdaten |
| [test_agent.py](tests/test_agent.py) | Agent mit echtem MCP-Server und echter Website, aber simuliertem Sprachmodell |
| [test_trace.py](tests/test_trace.py) | Detailansicht mit schwierigen Formulierungen, allen Aufträgen und Aufzeichnungen |
| [test_auswertung.py](tests/test_auswertung.py) | Auswertung mit künstlichen Protokollen |
| [test_messreihen.py](tests/test_messreihen.py) | Starten, Unterbrechen, Fortsetzen, Zeitgrenzen und Hardwarevergleich mit simuliertem Ollama |
| [test_systeminfo.py](tests/test_systeminfo.py) | Hardwareerkennung mit nachgestellten Ausgaben von macOS, Windows und einem Rechner ohne dedizierte Grafikkarte |

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [projektstand.md](docs/projektstand.md) | Anforderungen, Stand, offene Aufgaben |
| [entscheidungen.md](docs/entscheidungen.md) | Warum das Projekt so gebaut ist: Alternativen, Vor- und Nachteile, Folgen |
| [versuchsplan.md](docs/versuchsplan.md) | Forschungsfragen, Messreihen V1 bis V6, Befehle, Auswertung |
| [hardware.md](docs/hardware.md) | Hardwarevergleich auf drei Rechnern, Einrichtung unter macOS und Windows, Zeitlimits |
| [business.md](docs/business.md) | Business-Bezug und Reflexion, Grundlage für den Bericht |
| [demo.md](docs/demo.md) | Aufbau der Präsentation, Ablauf der Demo, Aufzeichnungen, Ersatzablauf |
| [agent.md](docs/agent.md) | Aufbau, Regeln, Laufprotokoll, Konfiguration und Grenzen des Agenten |
| [mcp_varianten.md](docs/mcp_varianten.md) | Unterschiede zwischen Variante A und B, Hypothesen |
| [fallstricke.md](docs/fallstricke.md) | Stolperstellen im Katalog |
| [vorstudien.md](docs/vorstudien.md) | Erfahrungen aus der Entwicklungsphase und daraus abgeleitete Verbesserungen |
| [lernweg.md](docs/lernweg.md) | Überraschungen, Fehler, Versionen und Commits |
