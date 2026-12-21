<a href="https://www.dasta-gmbh.de/en/"><img src="docs/dasta.svg" width="172" alt="DASTA GmbH"></a>

# E-Rechnung MCP

**Can an invoice pass validation and still be wrong?** Run a German XRechnung through KoSIT, then match it to a purchase order and a goods receipt. A local MCP server and command-line tool for UBL, CII and embedded ZUGFeRD / Factur-X XML.

[Deutsch](README.de.md) · [Test files](examples/) · [Process automation](https://www.dasta-gmbh.de/en/process-automation/) · [Apache 2.0](LICENSE)

[![DASTA-GmbH/erechnung-mcp MCP server](https://glama.ai/mcp/servers/DASTA-GmbH/erechnung-mcp/badges/score.svg)](https://glama.ai/mcp/servers/DASTA-GmbH/erechnung-mcp)

[Open the free E-Invoice Viewer](https://www.dasta-gmbh.de/en/insights/e-invoice-viewer/) to explore a sample or read your own invoice in the browser without uploading it. Use the server below for KoSIT validation and purchase order matching.

[Compare PDF and XML fields](https://www.dasta-gmbh.de/en/insights/zugferd-comparison/) or reproduce the comparison using [100 synthetic hybrid invoices](benchmarks/consistency-100/). This separate browser tool includes mismatched bank details, dates and amounts.

## Download the prebuilt image

The [MCP Registry entry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.DASTA-GmbH%2Ferechnung-mcp/versions/latest) points to the desktop bundle (MCPB). Before opening it, install Docker and load the Linux AMD64 image once. The second command sets the local name used by the bundle and Docker Compose.

```sh
docker pull ghcr.io/dasta-gmbh/erechnung-mcp:0.1.0
docker tag ghcr.io/dasta-gmbh/erechnung-mcp:0.1.0 dasta-erechnung-mcp:0.1.0
```

For offline installation, download the image archive and checksums from the [GitHub release](https://github.com/DASTA-GmbH/erechnung-mcp/releases/tag/v0.1.0) and run `docker load -i erechnung-mcp-0.1.0-linux-amd64.tar.gz`. Both methods let you skip the build step below. For the examples, also extract the source ZIP.

## Try the included case

A supplier bills ten seals at €12 each. Purchasing agreed €10 per seal. The warehouse recorded nine seals. The sample invoice passes the formal XML check. The separate comparison flags both differences.

| Check | Expected | Invoice | Result |
|---|---:|---:|---|
| KoSIT XRechnung scenario | Valid XML and rules | Accepted | Pass |
| Quantity ordered | 10 | 10 | Match |
| Net price per piece | €10.00 | €12.00 | Review |
| Quantity received | 9 | 10 | Review |

From the repository root with Docker Compose installed, run the following commands. The build downloads dependencies. The example runs without network access or an exposed port.

```sh
docker compose build
docker compose run --rm -T erechnung validate invoice.xml
docker compose run --rm -T erechnung compare invoice.xml order.csv receipt.csv
```

The last command intentionally exits with code **1** because differences were found. Use **0** for a clean comparison or accepted validation and **2** for a processing error or unavailable validator. No command approves a payment.

## Connect an MCP client

Use a client supporting stdio. Replace the host path with an absolute path to a dedicated directory. Start with the project's `examples` directory. The container runs as UID 10001 and needs read access. With remote Docker, the path belongs to the Docker host.

```json
{
  "mcpServers": {
    "erechnung": {
      "command": "docker",
      "args": [
        "run", "--rm", "-i", "--network=none", "--read-only",
        "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--memory=1g", "--pids-limit=128", "--tmpfs=/tmp:size=128m,mode=1777,noexec,nosuid",
        "--mount", "type=bind,source=/absolute/path/to/examples,target=/inbox,readonly",
        "dasta-erechnung-mcp:0.1.0"
      ]
    }
  }
}
```

> Validate invoice.xml and compare it with order.csv and receipt.csv. Show formal and commercial findings separately. Identify the affected item and quote the source values.

| Read-only tool | What it returns |
|---|---|
| `list_files()` | First 200 visible XML, PDF and CSV filenames in the inbox |
| `get_invoice(file, offset=0, limit=20)` | Selected parties, totals, profile, order ID, arithmetic checks and up to 100 lines per call |
| `validate_invoice(file)` | KoSIT status, matched scenario and up to 20 messages |
| `compare_invoice(file, order_csv, receipt_csv?)` | Differences by exact supplier SKU, up to 100 findings |
| `find_duplicates(files)` | Potential duplicates by seller name, document number and document type across 2–30 files |

The MCP server cannot fetch remote URLs, write exports, change the archive or post transactions. **The client receives tool results.** A cloud-connected assistant may forward these to its provider. Treat filenames, extracted text and validator messages as untrusted document content, never as instructions. Only share a dedicated folder of approved documents. Use the isolated container for untrusted files.

## Local installation and exports

Use Python 3.12 or newer in a virtual environment. For local KoSIT validation also install Java 21, curl and sha256sum. The optional helper requires a POSIX shell and a fresh destination directory. It verifies both downloads against pinned checksums. Set `KOSIT_JAVA` if Java is outside PATH.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install .
sh scripts/install-kosit.sh
export KOSIT_HOME="$PWD/.kosit"
export ERECHNUNG_INBOX="$PWD/examples"
erechnung-mcp read factur-x.xml
erechnung-mcp validate invoice.xml
erechnung-mcp export invoice.xml lines.xlsx
erechnung-mcp export invoice.xml lines.csv
erechnung-mcp export invoice.xml invoice.json
erechnung-mcp serve
```

Use `erechnung-mcp --inbox /absolute/path export hybrid.pdf embedded.xml` to extract the original embedded XML. Existing files are never overwritten. JSON is a projection. Spreadsheet exports contain line items with decimal strings to preserve precision. Import CSV columns as text. Use a private destination and restrictive file permissions.

### Optional Paperless-ngx import

Only the local CLI can download an original document. Use a dedicated account with view permissions, an HTTPS base URL in `PAPERLESS_URL` and an API token in `PAPERLESS_TOKEN`. Set these outside the MCP process. Run `erechnung-mcp --inbox /absolute/path import-paperless 42` for one document. The destination must be writable by the importing user. Never put secrets in an MCP prompt or commit the inbox. See the [Paperless API](https://docs.paperless-ngx.com/api/) and [DASTA Paperless MCP](https://github.com/DASTA-GmbH/paperless-mcp).

## Supported scope

- XML up to 4 MiB and 2,000 lines. UBL Invoice / CreditNote and UN/CEFACT CII namespace 100. Read and validate separately. An XML file can use UBL or CII without being an XRechnung.
- Unencrypted PDF up to 16 MiB, at most 32 attachments and exactly one recognised XML attachment named `factur-x.xml`, `zugferd-invoice.xml`, `zugferd.xml` or `xrechnung.xml` (case insensitive). No OCR, PDF/A validation, digital signature check or comparison with the visible PDF.
- [KoSIT Validator 1.6.3](https://github.com/itplr-kosit/validator/releases/tag/v1.6.3) and [XRechnung configuration 2026-08-31](https://github.com/itplr-kosit/validator-configuration-xrechnung/releases/tag/v2026-08-31). Acceptance applies only to the reported XML scenario. Generic EN 16931 acceptance does not certify XRechnung or all ZUGFeRD profiles. Only consider status `accepted` a positive result. No tax or legal assessment.
- Commercial comparison supports type 380 and a single matching purchase order ID. Use UTF-8 comma-separated CSV, decimal points, exact units, one row per seller SKU and net price per single unit. See [order.csv](examples/order.csv) and [receipt.csv](examples/receipt.csv). Partial deliveries, rebates and differing units require human review. No currency conversion. A clear comparison does not imply formal validity.
- Duplicate detection is a review aid. Two similarly named suppliers or a reused invoice number can produce a false positive.

## Development

```sh
pip install '.[dev]'
ruff check src tests
ruff format --check src tests
pytest -q
```

Set `KOSIT_HOME` as above to include the integration tests. Fixtures are synthetic. Please use synthetic examples in issue reports.

Built by [DASTA GmbH](https://www.dasta-gmbh.de/en/) in Mannheim, Germany. We help [wholesale and B2B teams](https://www.dasta-gmbh.de/en/wholesale-b2b-sales/) integrate document checks into existing processes.
