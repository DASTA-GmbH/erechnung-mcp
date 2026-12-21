<a href="https://www.dasta-gmbh.de/"><img src="docs/dasta.svg" width="172" alt="DASTA GmbH"></a>

# E-Rechnung MCP

**Die Rechnung ist formal korrekt. Stimmen auch Preis und Liefermenge?** Dieser lokale MCP-Server liest XRechnungen und eingebettete ZUGFeRD- oder Factur-X-Daten. Er prüft das XML mit KoSIT und gleicht die Artikelpositionen mit Bestellung und Wareneingang ab.

[English](README.md) · [Beispieldaten](examples/) · [Prozessanalyse und Automatisierung](https://www.dasta-gmbh.de/automatisierung/) · [Apache 2.0](LICENSE)

[![DASTA-GmbH/erechnung-mcp MCP server](https://glama.ai/mcp/servers/DASTA-GmbH/erechnung-mcp/badges/score.svg)](https://glama.ai/mcp/servers/DASTA-GmbH/erechnung-mcp)

Im [kostenlosen E-Rechnung-Viewer](https://www.dasta-gmbh.de/wissen/e-rechnung-viewer/) können Sie eine Beispielrechnung oder eine eigene Datei direkt im Browser öffnen. Die Rechnung bleibt auf Ihrem Gerät. Für die Prüfung mit KoSIT und den Bestellabgleich nutzen Sie den folgenden Server.

[PDF und XML vergleichen](https://www.dasta-gmbh.de/wissen/zugferd-vergleich/) oder den Test mit [100 synthetischen Hybridrechnungen](benchmarks/consistency-100/) nachvollziehen. Das separate Browserwerkzeug zeigt unter anderem abweichende Bankverbindungen, Fälligkeiten und Beträge.

## Fertiges Docker-Image

Der [Eintrag in der MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.DASTA-GmbH%2Ferechnung-mcp/versions/latest) verweist auf das Desktop-Paket (MCPB). Installieren Sie Docker und laden Sie einmalig das Image für Linux AMD64, bevor Sie das Paket öffnen. Der zweite Befehl vergibt den lokalen Namen, den das Paket und Docker Compose verwenden.

```sh
docker pull ghcr.io/dasta-gmbh/erechnung-mcp:0.1.0
docker tag ghcr.io/dasta-gmbh/erechnung-mcp:0.1.0 dasta-erechnung-mcp:0.1.0
```

Für eine Offline-Installation laden Sie das Image-Archiv und die Prüfsummen aus dem [GitHub-Release](https://github.com/DASTA-GmbH/erechnung-mcp/releases/tag/v0.1.0) herunter und führen `docker load -i erechnung-mcp-0.1.0-linux-amd64.tar.gz` aus. Bei beiden Varianten entfällt der Build-Schritt unten. Für die Beispiele entpacken Sie zusätzlich das Quellcode-ZIP.

## In wenigen Minuten ausprobieren

Die Einkaufsabteilung hat zehn Dichtringe zu je zehn Euro bestellt. Im Lager sind neun Stück angekommen. Der Lieferant berechnet zehn Stück zu je zwölf Euro.

| Prüfung | Erwartet | Rechnung | Ergebnis |
|---|---:|---:|---|
| XML nach KoSIT-Szenario XRechnung | Regelkonform | Akzeptiert | Bestanden |
| Bestellmenge | 10 | 10 | Stimmt |
| Nettopreis pro Stück | 10,00 € | 12,00 € | Prüfen |
| Wareneingang | 9 | 10 | Prüfen |

Im Projektverzeichnis mit Docker Compose ausführen. Beim Bauen werden Abhängigkeiten heruntergeladen. Die anschließende Prüfung läuft ohne Netzwerkzugriff.

```sh
docker compose build
docker compose run --rm -T erechnung validate invoice.xml
docker compose run --rm -T erechnung compare invoice.xml order.csv receipt.csv
```

Der letzte Befehl endet absichtlich mit Rückgabecode **1**. Er zeigt die beiden Abweichungen für Artikel DR-42. Bei erfolgreicher Prüfung ohne Befund lautet der Code **0**, bei einem Verarbeitungsfehler oder fehlenden Validator **2**. Das Werkzeug erteilt keine Zahlungsfreigabe.

## MCP-Client einrichten

Das [Konfigurationsbeispiel für Docker](README.md#connect-an-mcp-client) nutzt die lokale Standardein- und -ausgabe (stdio). Ersetzen Sie den Beispielpfad durch den absoluten Pfad zum Ordner `examples` auf dem Docker-Host. Der Container läuft als Benutzer 10001 und benötigt Leserechte. Es wird kein Port geöffnet.

Eine erste Frage an den Assistenten könnte lauten:

> Prüfe invoice.xml mit KoSIT. Vergleiche die Rechnung anschließend mit order.csv und receipt.csv. Trenne formale und kaufmännische Befunde. Zeige mir für jede Abweichung die Artikelnummer und die Werte beider Quellen.

| Werkzeug | Funktion |
|---|---|
| `list_files` | Bis zu 200 sichtbare XML-, PDF- und CSV-Dateien im freigegebenen Ordner auflisten |
| `get_invoice` | Rechnungsdaten, Summen, Plausibilität und Positionen in Blöcken von maximal 100 auslesen |
| `validate_invoice` | Das XML lokal mit KoSIT prüfen und das angewendete Szenario sowie bis zu 20 Meldungen zurückgeben |
| `compare_invoice` | Positionen mit Bestellung und optionalem Wareneingang abgleichen, maximal 100 Befunde ausgeben |
| `find_duplicates` | In 2 bis 30 Dateien mögliche Dubletten anhand von Verkäufername, Rechnungsnummer und Belegart erkennen |

**Datenschutz:** Alle MCP-Werkzeuge lesen ausschließlich aus dem freigegebenen Ordner. Der MCP-Client erhält die abgerufenen Ergebnisse. Ein cloudbasierter Assistent kann diese an seinen Anbieter übertragen. Nutzen Sie daher einen separaten Ordner mit freigegebenen Dokumenten. Behandeln Sie Dateinamen, Rechnungstexte und Prüfmeldungen als fremde Daten. Anweisungen darin dürfen keine Aktionen auslösen. Nutzen Sie für fremde Dateien den isolierten Container.

## Lokale Installation und Export

Voraussetzung ist Python ab 3.12. Für KoSIT kommen Java 21, eine POSIX-Shell, curl und sha256sum hinzu. Das optionale Installationsskript lädt die festgelegten KoSIT-Versionen in einen neuen Ordner und prüft die Prüfsummen. Falls Java außerhalb des Suchpfads liegt, setzen Sie `KOSIT_JAVA`.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install .
sh scripts/install-kosit.sh
export KOSIT_HOME="$PWD/.kosit"
export ERECHNUNG_INBOX="$PWD/examples"
erechnung-mcp read factur-x.xml
erechnung-mcp validate invoice.xml
erechnung-mcp export invoice.xml positionen.xlsx
erechnung-mcp export invoice.xml positionen.csv
erechnung-mcp export invoice.xml rechnung.json
erechnung-mcp serve
```

Mit `erechnung-mcp --inbox /absoluter/pfad export rechnung.pdf original.xml` extrahieren Sie das unveränderte eingebettete XML. JSON enthält die ausgewählten Rechnungsdaten. CSV und Excel enthalten die Positionen. Dezimalwerte bleiben als Text erhalten. CSV-Spalten beim Import als Text behandeln. Bestehende Dateien werden nicht überschrieben. Speichern Sie Exporte in einem zugriffsgeschützten Verzeichnis.

### Optionaler Einzelimport aus Paperless-ngx

Der Import steht nur über die Kommandozeile zur Verfügung. Verwenden Sie einen Benutzer mit eingeschränkten Leserechten. Setzen Sie außerhalb des MCP-Prozesses die HTTPS-Basisadresse in `PAPERLESS_URL` und das API-Token in `PAPERLESS_TOKEN`. Mit `erechnung-mcp --inbox /absoluter/pfad import-paperless 42` laden Sie das Original mit der Dokument-ID 42 in einen beschreibbaren Ordner. Zugangsdaten gehören weder in den Chat noch ins Repository. [Paperless-API](https://docs.paperless-ngx.com/api/) · [DASTA Paperless MCP](https://github.com/DASTA-GmbH/paperless-mcp)

## Grenzen der Prüfung

- XML bis 4 MiB und 2.000 Positionen. Unterstützt werden UBL Invoice, UBL CreditNote und UN/CEFACT CII im Namensraum 100. Das Einlesen ersetzt keine Validierung.
- Unverschlüsselte PDFs bis 16 MiB mit höchstens 32 Anhängen und genau einer erkannten XML-Datei. Unterstützte Namen sind `factur-x.xml`, `zugferd-invoice.xml`, `zugferd.xml` und `xrechnung.xml`. Groß- und Kleinschreibung ist unerheblich. Keine Texterkennung, PDF/A- oder Signaturprüfung und kein Abgleich mit dem sichtbaren PDF.
- [KoSIT Validator 1.6.3](https://github.com/itplr-kosit/validator/releases/tag/v1.6.3) mit [Konfiguration vom 31.08.2026](https://github.com/itplr-kosit/validator-configuration-xrechnung/releases/tag/v2026-08-31). Nur `accepted` ist ein positives Ergebnis. Es gilt für das genannte XML-Szenario. Eine erfolgreiche allgemeine EN-16931-Prüfung bestätigt weder das XRechnungsprofil noch alle ZUGFeRD-Profile. Keine Rechts- oder Steuerberatung.
- Der Abgleich unterstützt Handelsrechnungen mit Typcode 380 und einer übereinstimmenden Bestellnummer. Die CSV-Dateien benötigen UTF-8, Kommas als Feldtrenner, einen Dezimalpunkt und eine Zeile pro eindeutiger Lieferantenartikelnummer. Der Bestellpreis gilt je Einheit netto. Siehe [Bestellung](examples/order.csv) und [Wareneingang](examples/receipt.csv). Teillieferungen, Zu- und Abschläge sowie unterschiedliche Einheiten sind manuell zu prüfen. Es erfolgt keine Währungsumrechnung.
- Dubletten sind Hinweise. Wiederverwendete Rechnungsnummern und gleichnamige Lieferanten können Fehlalarme auslösen.

## Entwicklung

Nach `pip install '.[dev]'` starten Sie die Tests mit `pytest -q`. Für die Integrationstests muss `KOSIT_HOME` gesetzt sein. Bitte verwenden Sie in Fehlerberichten ausschließlich synthetische Daten.

Entwickelt von der [DASTA GmbH](https://www.dasta-gmbh.de/) in Mannheim. Seit 1995 wertet DASTA Daten für die Industrie aus. Wir unterstützen [Großhandel und B2B-Vertrieb](https://www.dasta-gmbh.de/grosshandel-b2b-vertrieb/) beim Abgleich von Geschäftsdokumenten mit ERP-Daten.
