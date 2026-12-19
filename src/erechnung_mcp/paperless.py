"""One-way, human-initiated Paperless import. Not exposed as an MCP tool."""

import http.client
import os
import re
from urllib.parse import urlsplit

from .reader import CII, CREDIT, MAX_PDF, UBL, InputError, extract_pdf, inbox, parse_xml


def fetch_document(document_id: int) -> bytes:
    base = urlsplit(os.environ.get("PAPERLESS_URL", ""))
    token = os.environ.get("PAPERLESS_TOKEN", "")
    if (
        base.scheme != "https"
        or not base.hostname
        or base.username is not None
        or base.query
        or base.fragment
        or not re.fullmatch(r"[a-zA-Z0-9._~-]+", token)
        or document_id < 1
    ):
        raise InputError("Provide a trusted HTTPS PAPERLESS_URL, PAPERLESS_TOKEN and a positive ID.")
    conn = http.client.HTTPSConnection(base.hostname, base.port, timeout=20)
    try:
        # Never follow a redirect with credentials. Get the original hybrid PDF.
        url = base.path.rstrip("/") + f"/api/documents/{document_id}/download/?original=true"
        conn.request("GET", url, headers={"Authorization": "Token " + token})
        response = conn.getresponse()
        if response.status != 200:
            raise InputError(f"Paperless returned HTTP {response.status}.")
        data = response.read(MAX_PDF + 1)
        if len(data) > MAX_PDF:
            raise InputError("Document too large.")
        return data
    except (OSError, http.client.HTTPException):
        raise InputError("Paperless request failed. Check URL, certificate and access.") from None
    finally:
        conn.close()


def import_document(document_id: int) -> str:
    data = fetch_document(document_id)
    pdf = data.startswith(b"%PDF-")
    root = parse_xml(extract_pdf(data) if pdf else data)
    if root.tag not in (UBL, CREDIT, CII):
        raise InputError("Unsupported invoice root or namespace.")
    target = inbox() / f"paperless-{document_id}.{'pdf' if pdf else 'xml'}"
    with target.open("xb") as out:
        out.write(data)
    return target.name
