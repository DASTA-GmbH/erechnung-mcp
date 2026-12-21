# Local three-way match for XRechnung · n8n

[Deutsch](#deutsch) · [DASTA E-Rechnung MCP](https://github.com/DASTA-GmbH/erechnung-mcp) · [View a demo invoice](https://www.dasta-gmbh.de/en/insights/e-invoice-viewer/)

Import **dasta-three-way-match.json** into a blank test workflow. Run it manually. Open **Compare lines and assign tasks** and choose the JSON output. No credentials, account integrations, external endpoints or activation are required. The four processing nodes use the n8n core nodes Manual Trigger, Code and XML. Tested in an isolated n8n 3.5.6 instance without outbound network access.

| Sample | Net difference | Review |
|---|---:|---|
| Price and receipt | EUR 30 | Purchasing checks EUR 20, warehouse checks EUR 10 |
| Price only | EUR 20 | Purchasing checks the price |
| Match | EUR 0 | No discrepancy in the fields checked |

**Try it.** In a test copy edit the first case in **Three sample cases**. Change the received quantity from 9 to 10. Run again. Only the price task remains. Change the order price from 10.00 to 12.00 and both discrepancies disappear. Change the ordered SKU only to see MANUAL.

The figures use integer cents. Ten invoiced units at EUR 12 minus nine units received at the ordered EUR 10 is EUR 30. Decompose this into 10 × (12 − 10) and (10 − 9) × 10. Never add the missing unit at EUR 12 a second time.

**Scope.** The XML comes from the synthetic [example](https://github.com/DASTA-GmbH/erechnung-mcp/tree/main/examples). The order and receipt arrays are snapshots of the example CSV rows with deliberate control variations. Only the demonstrated UBL prefixes and structure, one order, distinct SKUs, simple unit prices, positive integer quantities and EUR are supported. REVIEW and MANUAL require human attention. MATCH checks only selected fields. No formal validation, automatic approval, messages, file watchers or payment. Do not feed untrusted XML or real customer data into this example. Production use requires independent validation, access controls, retention limits, handling of partial deliveries, taxes and exceptions.

[Why the first discrepancy is €30 and how to test the split](https://www.dasta-gmbh.de/en/insights/n8n-invoice-matching/)

## Deutsch

Die JSON-Datei in einen leeren n8n-Testworkflow importieren und manuell starten. Im letzten Knoten die JSON-Ausgabe öffnen. Der erste Fall ergibt 30 Euro Nettodifferenz, davon 20 Euro wegen des Preises und 10 Euro wegen der Menge. Fall zwei ergibt 20 Euro, Fall drei null. Im Knoten „Three sample cases“ beim ersten Wareneingang die Menge von 9 auf 10 setzen und erneut starten. Jetzt bleibt nur der Preis zu klären. Ändert man zusätzlich den Bestellpreis auf 12.00, entfällt auch diese Abweichung.

Die XML und die aus den CSV-Beispielen übernommenen Werte sind fiktiv. Die Vorlage verarbeitet genau diese UBL-Struktur mit ganzzahligen Mengen, eindeutigen Artikelnummern, einfachen Stückpreisen und Euro. Sie erzeugt Prüflisten. Auch MATCH ist keine Zahlungsfreigabe. Unbekannte oder echte Dateien gehören nicht in diesen Test. Vor einem produktiven Einsatz sind unter anderem eine unabhängige XML-Prüfung, Berechtigungen, Löschfristen und Sonderfälle wie Teillieferungen zu klären.

[Warum die erste Abweichung 30 € beträgt und wie Sie die Aufteilung testen](https://www.dasta-gmbh.de/wissen/n8n-rechnungsabgleich/)

[Rechnung ansehen](https://www.dasta-gmbh.de/wissen/e-rechnung-viewer/) · DASTA GmbH · Apache-2.0
