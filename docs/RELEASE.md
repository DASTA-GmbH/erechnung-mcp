## Run locally with Docker (Linux x86-64)

Download the image archive and SHA256SUMS from the assets below. Verify and load the image once.

```sh
grep '  erechnung-mcp-0.1.0-linux-amd64.tar.gz$' SHA256SUMS | sha256sum -c -
docker load -i erechnung-mcp-0.1.0-linux-amd64.tar.gz
docker run --rm --network=none dasta-erechnung-mcp:0.1.0 --help
```

Open `erechnung-mcp.mcpb` in a compatible desktop client and select a dedicated invoice folder. The bundle launches the loaded Docker image over stdio with a read-only mount and no container network. Tool responses are available to your MCP client. Use approved sample data first. Other architectures can build from source.

**Deutsch** · Das fertige Image einmalig mit den obigen Befehlen laden. Danach das MCPB-Paket installieren und einen separaten Rechnungsordner auswählen. Der Server prüft das XML mit KoSIT und vergleicht Rechnungspositionen mit Bestellung und Wareneingang. Der sichtbare PDF-Inhalt wird nicht geprüft.

[English guide](https://github.com/DASTA-GmbH/erechnung-mcp/blob/v0.1.0/README.md) · [Deutsche Anleitung](https://github.com/DASTA-GmbH/erechnung-mcp/blob/v0.1.0/README.de.md) · [Examples](https://github.com/DASTA-GmbH/erechnung-mcp/tree/v0.1.0/examples)

The Python wheel requires separate dependencies and the optional KoSIT installation for validation. No document is submitted for payment.
