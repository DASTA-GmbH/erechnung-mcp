"""Local input boundary and a deliberately small, namespace-aware EN 16931 projection."""

import os
import re
import stat
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from xml.etree.ElementTree import Element, ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring

MAX_XML = 4 * 1024**2
MAX_PDF = 16 * 1024**2
NS = {
    "a": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "b": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "r": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "m": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "u": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
}
UBL = "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice"
CREDIT = "{urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2}CreditNote"
CII = "{" + NS["r"] + "}CrossIndustryInvoice"


class InputError(ValueError):
    """Only these messages are safe to return to a client."""


def inbox() -> Path:
    base = os.getenv("ERECHNUNG_INBOX")
    if not base or not Path(base).is_absolute() or not Path(base).is_dir():
        raise InputError("Configure ERECHNUNG_INBOX as an absolute directory.")
    return Path(base)


def load_file(name: str, suffixes: tuple[str, ...]) -> bytes:
    if (
        not name
        or name.startswith(".")
        or any(c in name for c in "/\\:")
        or not name.isprintable()
        or not name.lower().endswith(suffixes)
    ):
        raise InputError("Expected a visible filename in the inbox with a supported extension.")
    limit = MAX_PDF if name.lower().endswith(".pdf") else MAX_XML
    path = inbox() / name
    try:
        # POSIX uses O_NOFOLLOW to reject links atomically. Never read a pipe or device.
        if path.is_symlink() or not path.is_file():
            raise InputError("File unavailable.")
        flags = (
            os.O_RDONLY
            | getattr(os, "O_NOFOLLOW", 0)
            | getattr(os, "O_NONBLOCK", 0)
            | getattr(os, "O_BINARY", 0)
        )
        with os.fdopen(os.open(path, flags), "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise InputError("Expected regular file.")
            raw = f.read(limit + 1)
    except OSError:
        raise InputError("File unavailable.") from None
    if len(raw) > limit or not raw:
        raise InputError("Empty file or size limit exceeded.")
    return raw


def extract_pdf(raw: bytes) -> bytes:
    # Parse PDFs off-process to bound execution time and memory on Linux.
    try:
        job = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("pdf_worker.py"))],
            input=raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=12,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise InputError("PDF processing unavailable or timed out.") from None
    if job.returncode or not 0 < len(job.stdout) <= MAX_XML:
        raise InputError("Expected one readable, unencrypted invoice XML attachment in the PDF.")
    return job.stdout


def parse_xml(raw: bytes) -> Element:
    if not 0 < len(raw) <= MAX_XML:
        raise InputError("XML exceeds size limit or is empty.")
    try:
        return fromstring(raw, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    except (DefusedXmlException, ParseError, ValueError, LookupError, OverflowError):
        raise InputError("Invalid or unsafe XML.") from None


def read_source(name: str) -> tuple[bytes, Element]:
    raw = load_file(name, (".xml", ".pdf"))
    if name.lower().endswith(".pdf"):
        raw = extract_pdf(raw)
    root = parse_xml(raw)
    if root.tag not in (UBL, CREDIT, CII):
        raise InputError("Unsupported invoice root or namespace.")
    return raw, root


def text(node: Element, path: str, attr: str | None = None) -> str:
    el = node.find(path, NS)
    if el is None:
        return ""
    value = (el.get(attr, "") if attr else el.text or "").strip()
    if len(value) > 1024:
        raise InputError("Field exceeds 1024 characters.")
    return value


def number(value: str) -> Decimal:
    if not re.fullmatch(r"[+-]?[0-9]{1,16}(?:\.[0-9]{1,10})?", value):
        raise InputError("Invalid or missing decimal. Use a decimal point.")
    return Decimal(value)


def line_fields(node: Element, cii: bool, credit: bool = False) -> dict:
    if cii:
        q = "m:SpecifiedLineTradeDelivery/m:BilledQuantity"
        price = "m:SpecifiedLineTradeAgreement/m:NetPriceProductTradePrice/"
        base = price + "m:BasisQuantity"
        fields = {
            "line_id": "m:AssociatedDocumentLineDocument/m:LineID",
            "sku": "m:SpecifiedTradeProduct/m:SellerAssignedID",
            "name": "m:SpecifiedTradeProduct/m:Name",
            "price": price + "m:ChargeAmount",
            "net": "m:SpecifiedLineTradeSettlement/m:SpecifiedTradeSettlementLineMonetarySummation/m:LineTotalAmount",
        }
        adjustment = "m:SpecifiedLineTradeSettlement/m:SpecifiedTradeAllowanceCharge"
    else:
        q = "b:CreditedQuantity" if credit else "b:InvoicedQuantity"
        base = "a:Price/b:BaseQuantity"
        fields = {
            "line_id": "b:ID",
            "sku": "a:Item/a:SellersItemIdentification/b:ID",
            "name": "a:Item/b:Name",
            "price": "a:Price/b:PriceAmount",
            "net": "b:LineExtensionAmount",
        }
        adjustment = "a:AllowanceCharge"
    return {
        **{k: text(node, v) for k, v in fields.items()},
        "quantity": text(node, q),
        "unit": text(node, q, "unitCode"),
        "price_base": text(node, base) if node.find(base, NS) is not None else "1",
        "base_unit": text(node, base, "unitCode"),
        "has_adjustments": node.find(adjustment, NS) is not None,
    }


def project(root: Element) -> dict:
    credit = root.tag == CREDIT
    cii = root.tag == CII
    if cii:
        tx = "r:SupplyChainTradeTransaction/"
        agreement = tx + "m:ApplicableHeaderTradeAgreement/"
        settlement = tx + "m:ApplicableHeaderTradeSettlement/"
        total = settlement + "m:SpecifiedTradeSettlementHeaderMonetarySummation/"
        fields = {
            "profile": "r:ExchangedDocumentContext/m:GuidelineSpecifiedDocumentContextParameter/m:ID",
            "number": "r:ExchangedDocument/m:ID",
            "type_code": "r:ExchangedDocument/m:TypeCode",
            "date": "r:ExchangedDocument/m:IssueDateTime/u:DateTimeString",
            "seller": agreement + "m:SellerTradeParty/m:Name",
            "buyer": agreement + "m:BuyerTradeParty/m:Name",
            "order_id": agreement + "m:BuyerOrderReferencedDocument/m:IssuerAssignedID",
            "currency": settlement + "m:InvoiceCurrencyCode",
            "net": total + "m:TaxBasisTotalAmount",
            "gross": total + "m:GrandTotalAmount",
            "payable": total + "m:DuePayableAmount",
            "line_total": total + "m:LineTotalAmount",
        }
        lines = tx + "m:IncludedSupplyChainTradeLineItem"
        tax = total + "m:TaxTotalAmount"
        adjustments = settlement + "m:SpecifiedTradeAllowanceCharge"
    else:
        total = "a:LegalMonetaryTotal/"
        fields = {
            "profile": "b:CustomizationID",
            "number": "b:ID",
            "type_code": "b:CreditNoteTypeCode" if credit else "b:InvoiceTypeCode",
            "date": "b:IssueDate",
            "seller": "a:AccountingSupplierParty/a:Party/a:PartyLegalEntity/b:RegistrationName",
            "buyer": "a:AccountingCustomerParty/a:Party/a:PartyLegalEntity/b:RegistrationName",
            "order_id": "a:OrderReference/b:ID",
            "currency": "b:DocumentCurrencyCode",
            "net": total + "b:TaxExclusiveAmount",
            "gross": total + "b:TaxInclusiveAmount",
            "payable": total + "b:PayableAmount",
            "line_total": total + "b:LineExtensionAmount",
        }
        lines = "a:CreditNoteLine" if credit else "a:InvoiceLine"
        tax = "a:TaxTotal/b:TaxAmount"
        adjustments = "a:AllowanceCharge"
    result = {k: text(root, p) for k, p in fields.items()}
    if cii and re.fullmatch(r"[0-9]{8}", d := result["date"]):
        result["date"] = f"{d[:4]}-{d[4:6]}-{d[6:]}"
    taxes = [
        (t.text or "").strip() for t in root.findall(tax, NS) if t.get("currencyID") == result["currency"]
    ]
    items = root.findall(lines, NS)
    if len(items) > 2000:
        raise InputError("Limit of 2000 invoice lines exceeded.")
    return {
        **result,
        "syntax": "CII" if cii else ("UBL-CreditNote" if credit else "UBL-Invoice"),
        "tax": taxes[0] if len(taxes) == 1 else "",
        "has_adjustments": root.find(adjustments, NS) is not None,
        "lines": [line_fields(n, cii, credit) for n in items],
    }


def read_invoice(name: str) -> dict:
    return project(read_source(name)[1])
