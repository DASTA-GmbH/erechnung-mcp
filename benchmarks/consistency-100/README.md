# E-Invoice Consistency 100

[Deutsch](#deutsch) · [Browser comparison](https://www.dasta-gmbh.de/en/insights/zugferd-comparison/) · [Dataset card](data/README.md) · [Hugging Face](https://huggingface.co/datasets/Dasta-GmbH/e-invoice-consistency-100)

Use this standalone regression suite to check differences between a hybrid invoice page and its embedded Cross Industry Invoice. It does not change the MCP server or its response schema. For example, [DC-026](data/pdf/DC-026.pdf) has one fictional IBAN on the page and another in its [attachment](data/xml/DC-026.xml). The totals agree.

## Reproduce the comparison

Use a **separate working copy** of this folder on Linux. Tested with Node 22.22.1 and Chromium 140.0.7339.0. The dependency setup needs a network connection. The test intercepts the browser's requests and serves only local files. Each PDF is opened by PDF.js with dynamic code evaluation disabled. No inference service is involved.

```sh
set -eu
npm install --ignore-scripts --no-save playwright-core@1.55.0 pdfjs-dist@6.5.438
./node_modules/.bin/playwright-core install chromium
mkdir -p engine
cp node_modules/pdfjs-dist/legacy/build/pdf.min.mjs engine/pdf.js
cp node_modules/pdfjs-dist/legacy/build/pdf.worker.min.mjs engine/pdf.worker.js
(cd data && sha256sum -c SHA256SUMS)
node test.mjs data engine
diff -u data/observed.jsonl observed.jsonl
```

Set CHROMIUM to a local Chromium executable to use an existing installation. The matcher reads named XML attachments, groups horizontally aligned text fragments by rounded baseline and checks explicit labels in German or English. Case-sensitive identifiers, whitespace-normalised IBANs, calendar dates and EUR amounts are compared only when both sides have one usable value. The CII reference for net is TaxBasisTotalAmount. Line IDs must be numeric and explicitly labelled with the seller's item ID. Missing, ambiguous and unsupported values remain unknown. The expected values are only used by test.mjs after comparison. This code cannot detect hidden glyphs or verify how every PDF reader renders a page. It does not authorise payment.

## Generate a fresh test set

On Debian with fonts-dejavu-core installed, run the following from this directory using CPython 3.12.11. The output path must be a new, empty directory. The PDF metadata and identifiers can vary by run. Compare semantic outcomes instead of expecting identical PDF bytes.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
mkdir regenerated
.venv/bin/python generate.py regenerated
diff -u data/cases.jsonl regenerated/cases.jsonl
node test.mjs regenerated engine
diff -u data/observed.jsonl observed.jsonl
```

For redistribution include [the font notice](data/FONT-NOTICE.txt). For separate file-format checks use [veraPDF](https://verapdf.org/) 1.30.4 with flavour 3b and the [KoSIT validator configuration](https://github.com/itplr-kosit/validator-configuration-xrechnung/releases/tag/v2026-08-31). Apply its EN16931-CII-validation.xsl with Saxon to each XML and inspect the SVRL failed assertions. Those checks do not compare the two representations.

## Deutsch

[PDF und XML im Browser vergleichen](https://www.dasta-gmbh.de/wissen/zugferd-vergleich/) · [100 Testfälle](data/cases.jsonl) · [Ergebnisse](data/observed.jsonl)

Die 100 vollständig synthetischen Testrechnungen prüfen jeweils sieben Felder. Bei 65 Fällen unterscheiden sich gezielt einzelne Werte. 25 Rechnungen sind Kontrollfälle. Zehn Bildseiten lassen sich ohne OCR nicht auswerten. Das Programm vergleicht die extrahierbare Textebene mit dem XML-Anhang und kennzeichnet unklare Werte. Es ist kein Beleg für Echtheit, Normkonformität oder Zahlungsfreigabe. Die Datensätze eignen sich nicht für echte Buchungen. Die beiden Layouts stammen aus demselben Projekt wie die Vergleichslogik. Eine Erfolgsquote für fremde Rechnungen lässt sich daraus nicht ableiten.

Die Befehle oben starten den lokalen Vergleich und optional die Neuerzeugung. Die Beispieldaten liegen im Unterverzeichnis data. Die Dateiprüfung verwendet SHA-256. Die separate Browseranwendung ist kein zusätzliches MCP-Tool.

Code and template.xml © 2026 DASTA GmbH, Apache-2.0. Original synthetic fixtures and results in data/ © 2026 DASTA GmbH, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Fonts and third-party packages retain their own terms.
