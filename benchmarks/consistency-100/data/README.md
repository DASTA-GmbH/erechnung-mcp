---
license: cc-by-4.0
language:
- de
- en
tags:
- document-understanding
- invoice
- factur-x
- zugferd
- synthetic
- benchmarking
pretty_name: DASTA E-Invoice Consistency 100
size_categories:
- n<1K
configs:
- config_name: default
  data_files:
  - split: test
    path: cases.jsonl
---

# DASTA E-Invoice Consistency 100

Can a system flag a discrepancy between a human-readable invoice page and its structured XML? This release contains 100 synthetic hybrid PDFs, their exact embedded CII XML files, the expected values for both representations and field-level outcomes for a simple text extraction pipeline. Try [the comparison in English](https://www.dasta-gmbh.de/en/insights/zugferd-comparison/) or [the German version](https://www.dasta-gmbh.de/wissen/zugferd-vergleich/).

**Test data only.** No goods or services were supplied. Names, VAT identifiers, bank details and transactions are fictional. DE00 account placeholders are deliberately unusable. Never pay, file, book or submit these fixtures as invoices. Intentional discrepancies make some files unsuitable as compliant hybrid invoices.

## Contents and evaluation

Each line of cases.jsonl has a stable ID, category, page language, paths to PDF and XML, the authored page values, the XML values and expected comparison outcomes. Money is in EUR with decimal point, dates use YYYY-MM-DD. IDs use strings. Each document has one line. The seven keys are number (invoice ID), order (purchase order), due (date), iban, net (tax basis), gross (grand total) and item (seller's article ID on line 1). The PDF is the input. The XML sidecar exists for verification, and the viewer reads the attachment in the PDF.

| Category | Documents | Deliberate change on the page |
|---|---:|---|
| match | 25 | None |
| iban | 15 | Account placeholder |
| amounts | 15 | Both net and gross, with corresponding tax and unit price |
| number | 10 | Invoice ID |
| due | 10 | Due date |
| item | 15 | Seller's article ID |
| scan | 10 | Raster page, no extractable text. Authored values agree |

The expected outcome is per field. For the ten raster pages, **unknown** is the expected abstention for a text-only reader. An OCR application should compare the authored values instead. The order number has no dedicated mismatch group. It provides a control field in this release.

observed.jsonl records a browser run of the [reference implementation](https://github.com/DASTA-GmbH/erechnung-mcp/tree/main/benchmarks/consistency-100). We tested 700 outcomes across two controlled layouts. There were 550 equal values, 80 differences and 70 abstentions. All expected outcomes were reproduced. The generator and matcher were developed together by DASTA. This is a regression suite, not an independent estimate of accuracy on unfamiliar documents.

All PDF attachments were compared with the standalone XML byte for byte. All 100 files passed veraPDF 1.30.4 under PDF/A-3b. The generation step checked the Factur-X EN16931 XSD. No failed assertions were reported by EN16931-CII-validation.xsl from KoSIT configuration 2026-08-31. These checks cover separate technical layers. They do not prove semantic agreement, signature validity, a real payment account or compliance with all invoice requirements.

## Example

In DC-026 the page ends the fictional IBAN in 0226 while the attached XML ends it in 0026. Both gross totals are EUR 1,636.25. For the other six target fields the two representations agree. Check the first two files in the scan group, DC-091 and DC-092, for the expected handling of missing text.

## Kurzbeschreibung

100 synthetische PDF-Rechnungen mit eingebetteter CII-XML. 25 Kontrollfälle stimmen überein, 65 Fälle enthalten gezielte Unterschiede. Bei zehn Bildseiten bleibt ein reiner Textvergleich offen. Sollwerte, Ergebnisse und die unveränderten XML-Anhänge sind separat enthalten. Die Beispiele enthalten keine realen Rechnungen. Nicht buchen, bezahlen oder als Rechnungsvorlage verwenden. Auch ein technisch korrekter Dateiaufbau schließt inhaltliche Unterschiede nicht aus.

## Attribution

DASTA GmbH (2026). DASTA E-Invoice Consistency 100, version 1.0. [Hugging Face dataset](https://huggingface.co/datasets/Dasta-GmbH/e-invoice-consistency-100). Original synthetic data, expected values and computed results are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribute DASTA GmbH, cite the source, link to the licence and indicate changes. The embedded DejaVu font subsets retain their own terms in FONT-NOTICE.txt. The companion code is Apache-2.0.
