import asyncio
import csv
import io
import json
import os
import shutil
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openpyxl import load_workbook
from pypdf import PdfWriter

from erechnung_mcp.checks import compare, duplicate_candidates, plausibility, validate
from erechnung_mcp.export import export
from erechnung_mcp.reader import InputError, number, parse_xml, read_invoice

HERE = Path(__file__).resolve().parents[1]
EXAMPLES = HERE / "examples"
UBL = (EXAMPLES / "invoice.xml").read_text()


@pytest.fixture
def folder(monkeypatch, tmp_path):
    inbox = tmp_path / "inbox"
    shutil.copytree(EXAMPLES, inbox)
    monkeypatch.setenv("ERECHNUNG_INBOX", str(inbox))
    return inbox


def pdf(folder, attachments):
    writer = PdfWriter()
    writer.add_blank_page(80, 80)
    for name in attachments:
        writer.add_attachment(name, (folder / "factur-x.xml").read_bytes())
    stream = io.BytesIO()
    writer.write(stream)
    (folder / "invoice.pdf").write_bytes(stream.getvalue())


@pytest.mark.parametrize("filename,syntax", [("invoice.xml", "UBL-Invoice"), ("factur-x.xml", "CII")])
def test_examples(folder, filename, syntax):
    inv = read_invoice(filename)
    assert inv["syntax"] == syntax
    assert inv["seller"] == "Demo Industriebedarf GmbH"
    assert inv["date"] == "2026-12-01"
    assert inv["payable"] == "142.80"
    assert inv["tax"] == "22.80"
    assert not plausibility(inv)
    result = compare(filename, "order.csv", "receipt.csv")
    assert result["status"] == "review"
    assert [f["code"] for f in result["findings"]] == ["unit_price", "receipt_quantity"]


def test_credit_note(folder):
    xml = (
        UBL.replace("Invoice", "CreditNote")
        .replace("CreditNotedQuantity", "CreditedQuantity")
        .replace(">380<", ">381<")
    )
    (folder / "credit.xml").write_text(xml)
    assert read_invoice("credit.xml")["lines"][0]["quantity"] == "10"
    with pytest.raises(InputError):
        compare("credit.xml", "order.csv")


def test_matching(folder):
    (folder / "invoice.xml").write_text(
        UBL.replace(
            ">12.00</cbc:PriceAmount>",
            '>1200.00</cbc:PriceAmount><cbc:BaseQuantity unitCode="C62">100</cbc:BaseQuantity>',
        )
    )
    order = folder / "order.csv"
    order.write_text(order.read_text().replace("10.00", "12.00"))
    assert compare("invoice.xml", "order.csv")["finding_count"] == 0


@pytest.mark.parametrize(
    "old,new,expected",
    [("C62", "XBX", "order_unit"), ("EUR", "USD", "currency"), ("DR-42", "DR-55", "not_in_order")],
)
def test_comparison_flags(folder, old, new, expected):
    order = folder / "order.csv"
    order.write_text(order.read_text().replace(old, new))
    assert expected in [r["code"] for r in compare("invoice.xml", "order.csv")["findings"]]


@pytest.mark.parametrize(
    "change", ["duplicate", "missing", "wrong_order", "invalid_decimal", "wrong_columns"]
)
def test_ambiguous(folder, change):
    file = folder / "order.csv"
    order = file.read_text()
    file.write_text(
        {
            "duplicate": order + order.splitlines()[1],
            "missing": order.replace("DR-42", ""),
            "wrong_order": order.replace("PO-42", "PO-41"),
            "invalid_decimal": order.replace("10.00", "NaN"),
            "wrong_columns": order.replace("unit_price", "total"),
        }[change]
    )
    with pytest.raises(InputError):
        compare("invoice.xml", "order.csv")


def test_pdf(folder):
    pdf(folder, ["factur-x.xml"])
    assert read_invoice("invoice.pdf") == read_invoice("factur-x.xml")
    export("invoice.pdf", folder / "extracted.xml")
    assert (folder / "extracted.xml").read_bytes() == (folder / "factur-x.xml").read_bytes()
    assert duplicate_candidates(["invoice.pdf", "invoice.xml", "factur-x.xml"])["candidate_groups"] == [
        ["invoice.pdf", "factur-x.xml"]
    ]


@pytest.mark.parametrize(
    "names", [[], ["other.xml"], ["factur-x.xml", "zugferd-invoice.xml"], ["factur-x.xml", "factur-x.xml"]]
)
def test_missing_or_ambiguous_pdf(folder, names):
    pdf(folder, names)
    with pytest.raises(InputError):
        read_invoice("invoice.pdf")


@pytest.mark.parametrize(
    "file",
    [
        "../invoice.xml",
        "/etc/file.xml",
        ".hidden.xml",
        "nested/file.xml",
        "link.xml",
        "order.csv",
        "unknown.xml",
        "",
    ],
)
def test_inbox(folder, file):
    (folder / "link.xml").symlink_to(folder / "invoice.xml")
    with pytest.raises(InputError):
        read_invoice(file)


def test_xml(folder):
    with pytest.raises(InputError):
        parse_xml(b"<!DOCTYPE Invoice><Invoice/>")
    (folder / "wrong.xml").write_text(UBL.replace("Invoice-2", "Invoice-9"))
    with pytest.raises(InputError):
        read_invoice("wrong.xml")
    (folder / "bad.xml").write_text(UBL.replace("142.80", "150.00"))
    assert "net_plus_tax_not_gross" in plausibility(read_invoice("bad.xml"))


@pytest.mark.parametrize("value", ["nan", "Infinity", "1E999999", "100,00", "", "1.0x"])
def test_invalid_decimal(value):
    with pytest.raises(InputError):
        number(value)


def test_exports(folder):
    (folder / "input.xml").write_text(UBL.replace("Dichtring Typ A", "=1+1"))
    for ext in ["json", "csv", "xlsx"]:
        out = folder / f"export.{ext}"
        export("input.xml", out)
        with pytest.raises(FileExistsError):
            export("input.xml", out)
    assert json.loads((folder / "export.json").read_text())["lines"][0]["name"] == "=1+1"
    with (folder / "export.csv").open(encoding="utf-8-sig") as f:
        assert list(csv.DictReader(f))[0]["name"] == "'=1+1"
    sheet = load_workbook(folder / "export.xlsx").active
    assert sheet["E2"].data_type == "s"
    assert sheet["E2"].value == "=1+1"


def test_no_validator(monkeypatch, folder):
    monkeypatch.delenv("KOSIT_HOME", raising=False)
    assert validate("invoice.xml")["status"] == "unavailable"


@pytest.mark.skipif(not os.getenv("KOSIT_HOME"), reason="Optional KoSIT distribution not configured")
@pytest.mark.parametrize(
    "file,expected", [("invoice.xml", "accepted"), ("invoice.pdf", "accepted"), ("wrong.xml", "rejected")]
)
def test_kosit(folder, file, expected):
    pdf(folder, ["factur-x.xml"])
    (folder / "wrong.xml").write_text(UBL.replace("142.80", "200.80"))
    result = validate(file)
    assert result["status"] == expected, result
    if expected == "rejected":
        assert result["message_count"] >= 1
    else:
        assert ("XRechnung" if file.endswith("xml") else "CII") in result["scenario"]


def test_mcp(folder):
    async def run():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "erechnung_mcp.app", "--inbox", str(folder)],
            env={"PYTHONPATH": str(HERE / "src")},
        )
        async with (
            stdio_client(params) as (read, write),
            ClientSession(read, write, read_timeout_seconds=12) as client,
        ):
            await client.initialize()
            tools = (await client.list_tools()).tools
            assert len(tools) == 5 and all(t.annotations.read_only_hint for t in tools)
            for name, args, field in [
                ("list_files", {}, "files"),
                ("get_invoice", {"file": "invoice.xml"}, "lines"),
                ("compare_invoice", {"file": "invoice.xml", "order_csv": "order.csv"}, "findings"),
                ("find_duplicates", {"files": ["invoice.xml", "factur-x.xml"]}, "candidate_groups"),
                ("validate_invoice", {"file": "invoice.xml"}, "status"),
            ]:
                result = await client.call_tool(name, args)
                assert not result.is_error and field in result.structured_content, result
            assert (await client.call_tool("get_invoice", {"file": "../invoice.xml"})).is_error

    asyncio.run(run())


def test_paperless(folder, monkeypatch):
    from erechnung_mcp import paperless

    class TestConnection:
        def __init__(self, host, port, timeout):
            assert host == "paperless.example" and port is None and timeout > 0

        def request(self, method, path, headers):
            assert method == "GET" and path == "/archive/api/documents/42/download/?original=true"
            assert headers == {"Authorization": "Token example"}

        def getresponse(self):
            return self

        status = 200

        def read(self, n):
            return UBL.encode()

        def close(self):
            pass

    monkeypatch.setattr(paperless.http.client, "HTTPSConnection", TestConnection)
    monkeypatch.setenv("PAPERLESS_TOKEN", "example")
    monkeypatch.setenv("PAPERLESS_URL", "https://paperless.example/archive/")
    assert paperless.import_document(42) == "paperless-42.xml"
    assert (folder / "paperless-42.xml").read_text() == UBL
    with pytest.raises(FileExistsError):
        paperless.import_document(42)
    TestConnection.status = 302
    with pytest.raises(InputError):
        paperless.import_document(42)
    monkeypatch.setenv("PAPERLESS_URL", "http://paperless.example")
    with pytest.raises(InputError):
        paperless.import_document(42)


def test_paging_and_limits(folder):
    from erechnung_mcp.app import inspect_invoice

    result = inspect_invoice("invoice.xml", offset=1)
    assert result["lines"] == [] and result["line_count"] == 1
    with pytest.raises(InputError):
        inspect_invoice("invoice.xml", limit=101)
    (folder / "big.xml").write_bytes(b" " * (4 * 1024**2 + 1))
    with pytest.raises(InputError):
        read_invoice("big.xml")
