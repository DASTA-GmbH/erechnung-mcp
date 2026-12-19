"""Accounting plausibility and deterministic comparison. No fuzzy SKU matches."""

import csv
import io
import os
import subprocess
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory

from defusedxml.ElementTree import parse

from .reader import InputError, load_file, number, read_invoice, read_source


def plausibility(inv: dict) -> list[str]:
    issues = []
    for field in ("number", "seller", "buyer", "currency", "date", "type_code"):
        if not inv[field]:
            issues.append("missing_" + field)
    if not inv["lines"]:
        issues.append("no_lines")
    try:
        if number(inv["net"]) + number(inv["tax"]) != number(inv["gross"]):
            issues.append("net_plus_tax_not_gross")
        if sum(number(line["net"]) for line in inv["lines"]) != number(inv["line_total"]):
            issues.append("line_total_mismatch")
        if not inv["has_adjustments"] and number(inv["line_total"]) != number(inv["net"]):
            issues.append("line_total_not_net")
        number(inv["payable"])
    except InputError:
        issues.append("missing_or_invalid_amount")
    return issues


def validate(name: str) -> dict:
    raw, _ = read_source(name)
    home = os.getenv("KOSIT_HOME")
    java = which(os.getenv("KOSIT_JAVA", "java"))
    if not home or not java:
        return {"status": "unavailable", "reason": "Set KOSIT_HOME and install Java."}
    base = Path(home).resolve()
    if not all((base / f).is_file() for f in ("validator.jar", "scenarios.xml")):
        return {"status": "unavailable", "reason": "KoSIT distribution incomplete."}
    with TemporaryDirectory() as work:
        source = Path(work) / "input.xml"
        source.write_bytes(raw)
        command = [
            java,
            "-Xmx384m",
            "-Djava.awt.headless=true",
            "-jar",
            str(base / "validator.jar"),
            "-s",
            str(base / "scenarios.xml"),
            "-r",
            str(base),
            "-o",
            work,
            str(source),
        ]
        try:
            job = subprocess.run(
                command,
                cwd=work,
                timeout=60,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                check=False,
            )
            report = Path(work) / "input-report.xml"
            if report.stat().st_size > 32 * 1024**2:
                return {"status": "error", "reason": "Report too large."}
            root = parse(report, forbid_dtd=True).getroot()
        except (OSError, ValueError, SyntaxError, subprocess.TimeoutExpired):
            return {"status": "error", "reason": "Validator failed to produce a readable report."}
    ns = {
        "r": "http://www.xoev.de/de/validator/varl/1",
        "s": "http://www.xoev.de/de/validator/framework/1/scenarios",
    }
    scenario = root.findtext("r:scenarioMatched/s:scenario/s:name", "", ns)
    accepted = root.find("r:assessment/r:accept", ns) is not None
    rejected = root.find("r:assessment/r:reject", ns) is not None
    status = "error"
    if rejected:
        status = "rejected"
    elif accepted and job.returncode == 0 and scenario:
        status = "accepted"
    messages = root.findall("r:scenarioMatched/r:validationStepResult/r:message", ns)
    return {
        "status": status,
        "scenario": scenario,
        "engine": root.findtext("r:engine/r:name", "", ns),
        "scope": "XML only, selected scenario. No PDF/A or visual consistency checks.",
        "message_count": len(messages),
        "messages": [
            {
                "code": m.get("code"),
                "level": m.get("level"),
                "text": " ".join("".join(m.itertext()).split())[:400],
            }
            for m in messages[:20]
        ],
    }


def rows(name: str, order: bool) -> list[dict]:
    required = {"order_id", "sku", "quantity", "unit"}
    if order:
        required.update(("unit_price", "currency"))
    try:
        reader = csv.DictReader(
            io.StringIO(load_file(name, (".csv",)).decode("utf-8-sig"), newline=""), strict=True
        )
        headers = reader.fieldnames or []
        if not required.issubset(headers) or len(headers) != len(set(headers)):
            raise InputError("Expected comma-separated columns: " + ", ".join(sorted(required)))
        result = []
        for row in reader:
            if len(result) >= 2000 or None in row or not all((row[k] or "").strip() for k in required):
                raise InputError("Incomplete CSV row or more than 2000 rows.")
            clean = {k: row[k].strip() for k in required}
            if any(len(v) > 256 for v in clean.values()):
                raise InputError("CSV field too long.")
            if number(clean["quantity"]) < 0 or (order and number(clean["unit_price"]) < 0):
                raise InputError("Expected non-negative reference amounts.")
            result.append(clean)
    except (csv.Error, UnicodeError):
        raise InputError("Invalid UTF-8 CSV.") from None
    if not result:
        raise InputError("Empty reference table.")
    return result


def compare(invoice: str, order: str, receipt: str | None = None) -> dict:
    inv = read_invoice(invoice)
    order_rows = rows(order, True)
    receipt_rows = rows(receipt, False) if receipt else []
    if not inv["order_id"] or any(x["order_id"] != inv["order_id"] for x in order_rows + receipt_rows):
        raise InputError("A single matching purchase order ID is required in all documents.")
    if inv["type_code"] != "380" or inv["syntax"] == "UBL-CreditNote":
        raise InputError("Matching only supports commercial invoices (380).")
    findings = []

    def flag(sku, code, **details):
        findings.append(dict(sku=sku, code=code, **details))

    for issue in plausibility(inv):
        flag("", issue)
    if inv["has_adjustments"]:
        flag("", "header_adjustments_require_review")

    def index(records):
        unique = {}
        for line in records:
            key = line["sku"]
            if not key or key in unique:
                raise InputError("Each document needs one unambiguous row per seller SKU.")
            unique[key] = line
        return unique

    billed, ordered, received = map(index, (inv["lines"], order_rows, receipt_rows))
    with localcontext() as ctx:
        ctx.prec = 80
        for sku in sorted(billed.keys() | ordered.keys() | received.keys()):
            line = billed.get(sku)
            if not line:
                flag(sku, "not_in_invoice")
                continue
            qty, price, base = map(number, (line["quantity"], line["price"], line["price_base"]))
            if base <= 0 or price < 0 or qty < 0:
                raise InputError("Invalid price basis or negative line. Manual review required.")
            if line["has_adjustments"]:
                flag(sku, "line_adjustments_require_review")
            elif (price * qty / base).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) != number(
                line["net"]
            ):
                flag(sku, "line_arithmetic")
            if line["base_unit"] and line["base_unit"] != line["unit"]:
                flag(sku, "price_unit_mismatch")
                continue
            for source, ref in [("order", ordered.get(sku)), ("receipt", received.get(sku))]:
                if source == "receipt" and not receipt:
                    continue
                if not ref:
                    flag(sku, "not_in_" + source)
                    continue
                if line["unit"] != ref["unit"]:
                    flag(sku, source + "_unit", expected=ref["unit"], actual=line["unit"])
                    continue
                if qty != number(ref["quantity"]):
                    flag(
                        sku,
                        source + "_quantity",
                        expected=ref["quantity"],
                        actual=line["quantity"],
                        unit=line["unit"],
                    )
                if source == "order":
                    if ref["currency"] != inv["currency"]:
                        flag(sku, "currency", expected=ref["currency"], actual=inv["currency"])
                    elif number(ref["unit_price"]) * base != price:
                        flag(
                            sku,
                            "unit_price",
                            expected=ref["unit_price"],
                            actual_price=line["price"],
                            per=line["price_base"],
                            currency=inv["currency"],
                        )
    return {
        "status": "review" if findings else "no_differences_in_checked_fields",
        "invoice": inv["number"],
        "order_id": inv["order_id"],
        "receipt_checked": bool(receipt),
        "finding_count": len(findings),
        "findings": findings[:100],
        "truncated": len(findings) > 100,
    }


def duplicate_candidates(files: list[str]) -> dict:
    if not 2 <= len(files) <= 30 or len(set(files)) != len(files):
        raise InputError("Provide 2 to 30 distinct filenames.")
    groups = defaultdict(list)
    for name in files:
        doc = read_invoice(name)
        key = tuple(" ".join(doc[k].casefold().split()) for k in ("seller", "number", "type_code"))
        if not all(key):
            raise InputError("Seller, document number and type are required.")
        groups[key].append(name)
    return {
        "checked": len(files),
        "candidate_groups": [v for v in groups.values() if len(v) > 1],
        "criterion": "Same seller name, document number and type. Review manually.",
    }
