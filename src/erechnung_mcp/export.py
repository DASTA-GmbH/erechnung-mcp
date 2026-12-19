"""Exports are only written by a human at the CLI, never by an MCP request."""

import csv
import io
import json
from pathlib import Path

from openpyxl import Workbook

from .reader import InputError, project, read_source

COLUMNS = (
    "line_id",
    "sku",
    "name",
    "quantity",
    "unit",
    "price",
    "price_base",
    "base_unit",
    "net",
    "has_adjustments",
)


def table(inv):
    yield ("invoice", "currency", *COLUMNS)
    for line in inv["lines"]:
        yield (inv["number"], inv["currency"], *(str(line[k]) for k in COLUMNS))


def safe_cell(value: str) -> str:
    if value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")) or value.startswith(
        ("\t", "\r", "\n")
    ):
        return "'" + value
    return value


def export(source: str, target: Path):
    raw, root = read_source(source)
    inv = project(root)
    match target.suffix.lower():
        case ".xml":
            data = raw
        case ".json":
            data = json.dumps(inv, ensure_ascii=False, indent=2).encode()
        case ".csv":
            stream = io.StringIO(newline="")
            writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
            writer.writerows([safe_cell(c) for c in r] for r in table(inv))
            data = stream.getvalue().encode("utf-8-sig")
        case ".xlsx":
            book = Workbook()
            sheet = book.active
            sheet.title = "Invoice lines"
            sheet.freeze_panes = "A2"
            for row in table(inv):
                sheet.append(row)
                for cell in sheet[sheet.max_row]:
                    cell.data_type = "s"
            output = io.BytesIO()
            book.save(output)
            data = output.getvalue()
        case _:
            raise InputError("Choose .xml, .json, .csv or .xlsx.")
    with target.open("xb") as f:
        f.write(data)
