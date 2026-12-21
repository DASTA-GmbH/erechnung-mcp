# SPDX-License-Identifier: Apache-2.0
"""Create synthetic CII and hybrid PDF fixtures. See README for scope."""

import datetime as dt
import io
import json
import sys
from decimal import Decimal
from pathlib import Path

import pikepdf as pk
import pymupdf
from facturx import generate_from_binary
from lxml import etree as ET
from PIL import Image, ImageCms
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

FONT = Path("/usr/share/fonts/truetype/dejavu")
for name, suffix in [("Body", ""), ("Head", "-Bold")]:
    pdfmetrics.registerFont(TTFont(name, str(FONT / ("DejaVuSans" + suffix + ".ttf"))))
profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
types = (
    ["match"] * 25
    + ["iban"] * 15
    + ["amounts"] * 15
    + ["number"] * 10
    + ["due"] * 10
    + ["item"] * 15
    + ["scan"] * 10
)
labels = {
    "de": [
        "Rechnungsnummer",
        "Bestellnummer",
        "Fällig am",
        "IBAN",
        "Position 1 Artikel",
        "Nettobetrag",
        "Bruttobetrag",
    ],
    "en": [
        "Invoice number",
        "Purchase order",
        "Due date",
        "IBAN",
        "Line 1 item",
        "Net amount",
        "Gross amount",
    ],
}


def base(i):
    net = Decimal((i % 19 + 4) * 125)
    return dict(
        number=f"TEST-{i:04}",
        order=f"BEST-{2000 + i}",
        due=(dt.date(2027, 1, 1) + dt.timedelta(days=i % 25)).isoformat(),
        iban="DE00" + str(i).zfill(18),
        item="DR-" + str(5100 + i),
        net=f"{net:.2f}",
        gross=f"{net * Decimal('1.19'):.2f}",
    )


def values(i, kind):
    x = base(i)
    p = x.copy()
    if kind == "amounts":
        p.update(net=base(i + 1)["net"], gross=base(i + 1)["gross"])
    elif kind == "due":
        p["due"] = base(i + 3)["due"]
    elif kind in ("number", "iban", "item"):
        p[kind] = base(i + 200)[kind]
    return x, p


def cii(v):
    doc = ET.parse(str(Path(__file__).with_name("template.xml")))
    ns = doc.getroot().nsmap

    def one(name):
        return doc.find(".//" + name, ns)

    def ram(tag):
        return "{" + ns["ram"] + "}" + tag

    def sub(parent, name, text=None):
        return (
            ET.SubElement(parent, ram(name))
            if text is None
            else add(parent, name, text)
        )

    def add(parent, name, text):
        s = ET.SubElement(parent, ram(name))
        s.text = text
        return s

    one("rsm:ExchangedDocument/ram:ID").text = v["number"]
    one("ram:SellerAssignedID").text = v["item"]
    one("ram:IssuerAssignedID").text = v["order"]
    one("ram:SellerTradeParty/ram:Name").text = "Testwerk Nord (FIKTIV)"
    one("ram:BuyerTradeParty/ram:Name").text = "Testwerk West (FIKTIV)"
    one("ram:SpecifiedTaxRegistration/ram:ID").text = "DE000000000"
    for name in ["LineTotalAmount", "TaxBasisTotalAmount"]:
        for el in doc.findall(".//ram:" + name, ns):
            el.text = v["net"]
    one("ram:ChargeAmount").text = f"{Decimal(v['net']) / 10:.2f}"
    one("ram:BasisAmount").text = v["net"]
    for name in ["GrandTotalAmount", "DuePayableAmount"]:
        one("ram:" + name).text = v["gross"]
    for name in ["TaxTotalAmount", "CalculatedAmount"]:
        one("ram:" + name).text = f"{Decimal(v['gross']) - Decimal(v['net']):.2f}"
    pm = ET.Element(ram("SpecifiedTradeSettlementPaymentMeans"))
    sub(pm, "TypeCode", "58")
    sub(sub(pm, "PayeePartyCreditorFinancialAccount"), "IBANID", v["iban"])
    one("ram:InvoiceCurrencyCode").addnext(pm)
    terms = one("ram:SpecifiedTradePaymentTerms")
    terms.remove(terms[0])
    t = ET.SubElement(
        sub(terms, "DueDateDateTime"), "{" + ns["udt"] + "}DateTimeString", format="102"
    )
    t.text = v["due"].replace("-", "")
    return ET.tostring(doc, encoding="UTF-8", xml_declaration=True, pretty_print=True)


def page(v, lang, scan):
    b = io.BytesIO()

    def canvas(buf):
        return Canvas(
            buf,
            pagesize=(595, 842),
            initialFontName="Body",
            invariant=1,
            pdfVersion=(1, 7),
        )

    c = canvas(b)

    def line(x, y, txt, size=11, colour="#193753", font="Body"):
        c.setFillColor(colour)
        c.setFont(font, size)
        c.drawString(x, y, txt)

    de = lang == "de"
    money = lambda x: (
        (
            (f"{Decimal(x):,.2f}".translate(str.maketrans(",.", ".,")))
            if de
            else f"{Decimal(x):,.2f}"
        )
        + " EUR"
    )
    c.setFillColor("#102e49")
    c.rect(0, 690, 595, 152, stroke=0, fill=1)
    line(
        44,
        793,
        "DASTA   /   TEST DATA                                     CII     +     PDF",
        11,
        "#ccedf6",
        "Head",
    )
    line(44, 739, "Musterrechnung" if de else "Sample invoice", 26, "#ffffff", "Head")
    line(
        44,
        708,
        "01.12.2026    /    Testwerk Nord (FIKTIV)    >    Testwerk West (FIKTIV)",
        11,
        "#ffffff",
    )
    line(
        44,
        644,
        "TEST ONLY    /    NICHT BEZAHLEN    /    NO PAYMENT",
        13,
        "#b41f3d",
        "Head",
    )
    due = dt.date.fromisoformat(v["due"]).strftime("%d.%m.%Y") if de else v["due"]
    vals = [
        v["number"],
        v["order"],
        due,
        " ".join(v["iban"][j : j + 4] for j in range(0, 22, 4)),
        v["item"],
        money(v["net"]),
        money(v["gross"]),
    ]
    for j, (name, val) in enumerate(zip(labels[lang], vals)):
        y = 585 - j * 53
        if not j % 2:
            c.setFillColor("#edf4f9")
            c.rect(35, y - 15, 525, 43, stroke=0, fill=1)
        line(47, y, name + ":", 12)
        line(229 if de else 202, y, val, 13, "#113758", "Head")
    line(
        46,
        195,
        "10 × Dichtring Typ A   /   "
        + money(Decimal(v["net"]) / 10)
        + "    ·    VAT 19 %   /   "
        + money(Decimal(v["gross"]) - Decimal(v["net"])),
    )
    line(
        46, 143, "Fiktive Kontodaten. Nur für Softwaretests. Keine echte Rechnung.", 10
    )
    line(
        46,
        124,
        "Fictional account details. Software testing only. No goods or services supplied.",
        10,
    )
    line(46, 60, "DASTA GmbH   /   E-Invoice Consistency 100    ·    CC BY 4.0", 10)
    c.save()
    if scan:
        with pymupdf.open(stream=b.getvalue(), filetype="pdf") as pdf:
            pix = pdf[0].get_pixmap(matrix=pymupdf.Matrix(1.35, 1.35))
            im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        b = io.BytesIO()
        c = canvas(b)
        from reportlab.lib.utils import ImageReader

        c.drawImage(ImageReader(im), 0, 0, width=595, height=842)
        c.save()
    return b.getvalue()


def hybrid(body, xml):
    raw = generate_from_binary(
        body,
        xml,
        flavor="factur-x",
        level="en16931",
        check_xsd=True,
        afrelationship="alternative",
    )
    with pk.Pdf.open(io.BytesIO(raw)) as pdf:
        icc = pdf.make_stream(profile)
        icc.N = 3
        pdf.Root.OutputIntents = pk.Array(
            [
                pk.Dictionary(
                    Type=pk.Name.OutputIntent,
                    S=pk.Name.GTS_PDFA1,
                    OutputConditionIdentifier="sRGB",
                    DestOutputProfile=icc,
                )
            ]
        )
        b = io.BytesIO()
        pdf.save(
            b, force_version="1.7", deterministic_id=True, fix_metadata_version=False
        )
        return b.getvalue()


def generate(out, count=100):
    for subdir in ["pdf", "xml"]:
        (out / subdir).mkdir(exist_ok=True, parents=True)
    records = []
    for i, kind in enumerate(types[:count], 1):
        id = f"DC-{i:03}"
        lang = "de" if i % 2 else "en"
        x, p = values(i, kind)
        xml = cii(x)
        pdf = hybrid(page(p, lang, kind == "scan"), xml)
        with pk.Pdf.open(io.BytesIO(pdf)) as doc:
            assert doc.attachments["factur-x.xml"].get_file().read_bytes() == xml
        (out / "xml" / f"{id}.xml").write_bytes(xml)
        (out / "pdf" / f"{id}.pdf").write_bytes(pdf)
        outcome = {
            k: (
                "unknown"
                if kind == "scan"
                else "match"
                if x[k] == p[k]
                else "different"
            )
            for k in x
        }
        records.append(
            dict(
                id=id,
                category=kind,
                language=lang,
                pdf="pdf/" + id + ".pdf",
                xml="xml/" + id + ".xml",
                page_values=p,
                xml_values=x,
                expected=outcome,
            )
        )
    (out / "cases.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
        encoding="utf-8",
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 100)
