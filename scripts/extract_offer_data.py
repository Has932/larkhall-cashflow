"""Extract Larkhall's wholesale invoices and Cafes tab into CSVs for the Offer page.

Usage: python scripts/extract_offer_data.py /path/to/keane-keith-pack
Requires: pip install pypdf openpyxl
"""

import csv
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
from pypdf import PdfReader

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "data" / "larkhall"
INVOICE_DIRS = ["worked-examples/larkhall/sales-invoices", "clients/larkhall/sales-invoices"]
SPREADSHEET = "clients/larkhall/spreadsheet/Larkhall accounts 2026-27.xlsx"
COFFEE_LINE = re.compile(r"^(?P<product>.+?) \(1 kg\) (?P<qty>\d+) kg £(?P<price>[\d,.]+) 0% £(?P<net>[\d,.]+)", re.M)


def parse_invoice(path: Path) -> dict:
    text = "\n".join(page.extract_text() for page in PdfReader(path).pages)
    number = re.search(r"Number\s+(LCR-\d+)", text).group(1)
    date = datetime.strptime(re.search(r"\nDate\s+(\d\d/\d\d/\d{4})", text).group(1), "%d/%m/%Y").date()
    customer = re.search(r"BILL TO PAYMENT DETAILS\n(.+)", text).group(1).strip()
    currency = re.search(r"Currency\s+(\w+)", text).group(1)
    lines = [m.groupdict() for m in COFFEE_LINE.finditer(text)]
    coffee_kg = sum(int(line["qty"]) for line in lines)
    return {
        "invoice_no": number,
        "invoice_date": date.isoformat(),
        "customer": customer,
        "currency": currency,
        "coffee_kg": coffee_kg if lines else "",
        "coffee_net_gbp": f"{sum(float(l['net'].replace(',', '')) for l in lines):.2f}" if lines else "",
        "coffee_lines": "; ".join(f"{l['product']} {l['qty']} kg @ £{l['price']}/kg" for l in lines),
        "source_file": f"data/larkhall/sales-invoices/{path.name}",
    }


def main(pack: Path) -> None:
    pdf_dir = OUT / "sales-invoices"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for rel in INVOICE_DIRS:
        for pdf in sorted((pack / rel).glob("LCR-*.pdf")):
            shutil.copy2(pdf, pdf_dir / pdf.name)
            rows.append(parse_invoice(pdf))
    rows.sort(key=lambda r: (r["invoice_date"], r["invoice_no"]))
    with open(OUT / "wholesale_invoices.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    ws = openpyxl.load_workbook(pack / SPREADSHEET, data_only=True)["Cafes"]
    values = [r for r in ws.iter_rows(values_only=True) if any(r)]
    header_idx = next(i for i, r in enumerate(values) if r[0] == "Cafe Name")
    header = ["cafe", "contact", "email", "terms_days", "usual_monthly_kg", "machine_rental", "price_guide"]
    with open(OUT / "cafes.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header + ["source"])
        for i, r in enumerate(values[header_idx + 1:], start=header_idx + 2):
            if r[0]:
                writer.writerow(list(r[:7]) + [f"{SPREADSHEET} (Cafes tab, row {i})"])
    print(f"{len(rows)} invoices -> {OUT / 'wholesale_invoices.csv'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
