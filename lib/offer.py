"""Read the forwarded Steamline enquiry and Larkhall's wholesale invoices for the Offer page.

Units follow the team convention: kilograms (kg), pounds (£) and calendar days.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from email import policy
from email.parser import BytesParser
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parent.parent
THIS_WEEK = REPO / "this-week"
DATA = REPO / "data" / "larkhall"
FORWARD_MARKER = re.compile(r"^-{5,}\s*Forwarded message\s*-{5,}\s*$", re.M)
WEEKS_PER_MONTH = 52 / 12
NEEDS_CONFIRMATION = "Needs confirmation"


@dataclass
class Enquiry:
    path: Path
    forwarded_by: str
    forwarded_to: str
    forwarded_date: str
    subject: str
    forwarder_note: str
    original_from: str
    original_date: str
    original_subject: str
    original_body: str


@dataclass
class Term:
    name: str
    stated: str
    excerpt: str | None
    to_confirm: str
    questions: list[str] = field(default_factory=list)
    estimate: str | None = None
    missing: bool = False
    match_text: str | None = None

    @property
    def status(self) -> str:
        return NEEDS_CONFIRMATION if self.missing or not self.excerpt else "Stated in enquiry"


def find_enquiry(root: Path = THIS_WEEK, keyword: str = "steamline") -> Path | None:
    for path in sorted(root.rglob("*.eml")):
        if keyword in path.read_text(errors="ignore").lower():
            return path
    return None


def _header(block: str, name: str) -> str:
    match = re.search(rf"^{name}:\s*(.+)$", block, re.M)
    return match.group(1).strip() if match else ""


def parse_enquiry(path: Path) -> Enquiry:
    msg = BytesParser(policy=policy.default).parse(path.open("rb"))
    body = msg.get_body(preferencelist=("plain",)).get_content()
    parts = FORWARD_MARKER.split(body, maxsplit=1)
    if len(parts) != 2:
        raise ValueError(f"No forwarded message found in {path.name}")
    note, forwarded = parts
    headers, _, original = forwarded.strip().partition("\n\n")
    return Enquiry(
        path=path,
        forwarded_by=str(msg["From"]),
        forwarded_to=str(msg["To"]),
        forwarded_date=str(msg["Date"]),
        subject=str(msg["Subject"]),
        forwarder_note=note.strip(),
        original_from=_header(headers, "From"),
        original_date=_header(headers, "Date"),
        original_subject=_header(headers, "Subject"),
        original_body=original.strip(),
    )


def sentences(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", text)
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+", flat) if s.strip()]


def find_sentence(text: str, pattern: str) -> tuple[str, re.Match] | tuple[None, None]:
    for sentence in sentences(text):
        match = re.search(pattern, sentence, re.I)
        if match:
            return sentence, match
    return None, None


def extract_terms(body: str) -> list[Term]:
    terms = []

    qty_sentence, qty = find_sentence(body, r"(?P<approx>about|around|roughly|approximately)?\s*(?P<kg>[\d,]+)\s*kg\s*(?:a|per)\s*(?P<period>month|week)")
    if qty:
        kg = int(qty["kg"].replace(",", ""))
        period = qty["period"].lower()
        approx = f"{qty['approx']} " if qty["approx"] else ""
        product = re.search(r"kg\s*(?:a|per)\s*(?:month|week)\s+of\s+([A-Z][\w ]+?)(?:,|\.|$)", qty_sentence)
        stated = f"{approx}{kg:,} kg per {period}" + (f" of {product.group(1)}" if product else "")
        per_week = kg / WEEKS_PER_MONTH if period == "month" else kg
        questions = []
        if period == "month":
            questions.append(f"How many kilograms would you need in each weekly delivery? {kg:,} kg a month works out at roughly {per_week:,.0f} kg a week - is that right?")
        if qty["approx"]:
            questions.append(f"Is {kg:,} kg a month a firm minimum, or could the volume vary from month to month?")
        terms.append(Term(
            name="Quantity",
            stated=stated,
            excerpt=qty_sentence,
            to_confirm="Kilograms per delivery (only a monthly figure is given); whether the volume is fixed or approximate.",
            questions=questions,
            estimate=f"Estimate: ~{per_week:,.0f} kg per weekly delivery ({kg:,} kg/month x 12 / 52). Not stated by Priya." if period == "month" else None,
            match_text=qty.group(0).strip(),
        ))
    else:
        terms.append(Term("Quantity", NEEDS_CONFIRMATION, None, "No quantity found in the enquiry.",
                          ["How many kilograms would you need in each delivery?"]))

    freq_sentence, freq = find_sentence(body, r"delivered\s+(?P<freq>weekly|fortnightly|monthly|daily)(?P<rest>[^.]*)")
    if freq:
        where = re.search(r"to (our [^.]+)", freq["rest"])
        start_sentence, start = find_sentence(body, r"from (?P<date>\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December))")
        stated = f"{freq['freq'].capitalize()}" + (f", to {where.group(1)}" if where else "")
        questions = ["Which day of the week should each delivery arrive at your Vauxhall kitchen?" if where and "Vauxhall" in where.group(1)
                     else "Which day of the week should each delivery arrive?"]
        if start:
            questions.append(f"Would the first delivery be on {start['date']}, or should it arrive before then?")
        terms.append(Term(
            name="Delivery frequency",
            stated=stated,
            excerpt=freq_sentence,
            to_confirm="Delivery day and the date of the first delivery.",
            questions=questions,
            match_text=freq.group(0).strip(),
        ))
    else:
        terms.append(Term("Delivery frequency", NEEDS_CONFIRMATION, None, "No delivery schedule found in the enquiry.",
                          ["How often would you like deliveries, and to which address?"]))

    price_sentence, price = find_sentence(body, r"£\s*(?P<price>[\d.]+)\s*(?:per kilo|per kg|/kg|a kilo)")
    if price:
        terms.append(Term("Price", f"£{price['price']} per kg", price_sentence, "Whether the price includes delivery.",
                          match_text=price.group(0)))
    else:
        ask_sentence, _ = find_sentence(body, r"price per kilo")
        fixed_sentence, _ = find_sentence(body, r"price fixed")
        excerpt = " ".join(s for s in dict.fromkeys([fixed_sentence, ask_sentence]) if s) or None
        terms.append(Term(
            name="Price",
            stated=NEEDS_CONFIRMATION + " - no price given; Priya asks Larkhall for its best price per kilo, fixed for 12 months.",
            excerpt=excerpt,
            to_confirm="Larkhall must propose £ per kg. Unclear whether the fixed price should include delivery to Vauxhall.",
            questions=["Should our fixed price per kilo include delivery to your Vauxhall kitchen, or would you prefer delivery priced separately?"],
            missing=True,
            match_text="price per kilo",
        ))

    pay_sentence, pay = find_sentence(body, r"(?P<days>\d+)\s*days?\s*(?:from|after)\s*(?P<trigger>invoice|delivery|receipt|month[- ]end)")
    if pay:
        trigger = pay["trigger"].lower()
        questions = []
        if trigger == "invoice":
            questions.append("Would you like us to invoice each weekly delivery, or send one invoice a month?")
        else:
            questions.append(f"Would the {pay['days']} days run from the invoice date or the delivery date?")
        terms.append(Term(
            name="Payment terms",
            stated=f"{pay['days']} calendar days from {trigger}",
            excerpt=pay_sentence,
            to_confirm="When the invoice is raised (per delivery or monthly) - this decides when cash actually arrives.",
            questions=questions,
            match_text=pay.group(0),
        ))
    else:
        terms.append(Term("Payment terms", NEEDS_CONFIRMATION, None, "No payment terms found.",
                          ["What payment terms would you expect, and would they run from the invoice date or the delivery date?"]))
    return terms


def other_details(body: str) -> list[tuple[str, str, str]]:
    checks = [
        ("Product", r"of (Arch Rival)", "{0}"),
        ("Cafes supplied", r"all (\d+) Steamline cafes", "{0} Steamline cafes"),
        ("Start date", r"from (\d{1,2} \w+)\. ", "From {0}"),
        ("Agreement length", r"(\d+)-month agreement", "{0} months"),
        ("Reply deadline", r"by (\d{1,2} \w+)\?", "Price and delivery plan by {0}"),
    ]
    flat = re.sub(r"\s+", " ", body)
    found = []
    for label, pattern, fmt in checks:
        match = re.search(pattern, flat)
        if match:
            sentence, _ = find_sentence(body, pattern)
            found.append((label, fmt.format(match.group(1)), sentence or match.group(0)))
    return found


def load_invoices(path: Path = DATA / "wholesale_invoices.csv") -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["invoice_date"])


def load_cafes(path: Path = DATA / "cafes.csv") -> pd.DataFrame:
    return pd.read_csv(path)


def customer_summary(invoices: pd.DataFrame) -> pd.DataFrame:
    """Average monthly kg per customer from kg-based (GBP) invoices, over the months covered."""
    kg = invoices.dropna(subset=["coffee_kg"]).copy()
    kg["month"] = kg["invoice_date"].dt.to_period("M")
    months = kg["month"].nunique()
    grouped = kg.groupby("customer").agg(
        invoices=("invoice_no", "count"),
        total_kg=("coffee_kg", "sum"),
        largest_invoice_kg=("coffee_kg", "max"),
    )
    grouped["months_covered"] = months
    grouped["avg_monthly_kg"] = grouped["total_kg"] / months
    grouped["invoices_per_month"] = grouped["invoices"] / months
    return grouped.sort_values("avg_monthly_kg", ascending=False).reset_index()


def monthly_kg(invoices: pd.DataFrame, customer: str) -> pd.DataFrame:
    rows = invoices[(invoices["customer"] == customer)].dropna(subset=["coffee_kg"]).copy()
    rows["month"] = rows["invoice_date"].dt.to_period("M").astype(str)
    return rows.groupby("month").agg(invoices=("invoice_no", "count"), kg=("coffee_kg", "sum"),
                                     invoice_numbers=("invoice_no", ", ".join)).reset_index()


def highlight(text: str, needle: str | None) -> str:
    flat = re.sub(r"\s+", " ", text)
    if not needle or needle not in flat:
        return flat
    return flat.replace(needle, f"**:orange-background[{needle}]**")


def draft_reply(questions: list[str], recipient_first_name: str = "Priya", sender: str = "Maya") -> str:
    if not questions:
        return ""
    numbered = "\n".join(f"{i}. {q}" for i, q in enumerate(questions, start=1))
    return (
        f"Hi {recipient_first_name},\n\n"
        "Thanks so much for getting in touch - it was great to meet you at the expo. "
        "Before I send our price per kilo and delivery plan, could you help me with a few details?\n\n"
        f"{numbered}\n\n"
        "Thanks,\n"
        f"{sender}"
    )
