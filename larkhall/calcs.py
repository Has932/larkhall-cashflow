import csv
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_CEILING
from math import ceil
from pathlib import Path
from typing import NamedTuple

BLUEBELL_TERMS = ("bluebell_coffee_imports_BCI-5478.pdf: Date 07/09/2026 · Due Date 07/10/2026; "
                  "bluebell_coffee_imports_BCI-5549.pdf: Date 09/11/2026 · Due Date 09/12/2026")
BAG_TERMS = "pressmark_packaging_PM-2026-1018.pdf: Date 14/10/2026 · Due Date 13/11/2026"
CARTON_TERMS = "pressmark_packaging_PM-2026-1120.pdf: Date 20/11/2026 · Due Date 20/12/2026"
COURIER_TERMS = ("dashline_couriers_DL-UK-202611.pdf: Date 24/11/2026 · Due Date 27/11/2026 "
                 "(monthly bill; no Steamline terms)")


class DeliveryPrice(NamedTuple):
    green_kg: Decimal
    beans: Decimal
    bags: int
    cartons: int
    packaging: Decimal
    revenue: Decimal
    cost: Decimal
    left: Decimal
    margin: Decimal | None
    break_even: Decimal


def price_delivery(roasted_kg, price, yield_pct, green_rate, bag_rate, carton_rate,
                   carton_capacity, delivery_charge):
    roasted, price, yield_pct, green_rate, bag_rate, carton_rate, carton_capacity, delivery = (
        Decimal(str(value)) for value in (
            roasted_kg, price, yield_pct, green_rate, bag_rate, carton_rate,
            carton_capacity, delivery_charge,
        )
    )
    green_kg = roasted * 100 / yield_pct
    beans = green_kg * green_rate
    bags, cartons = ceil(roasted), ceil(roasted / carton_capacity)
    packaging = bags * bag_rate + cartons * carton_rate
    revenue = roasted * price
    cost = beans + packaging + delivery
    left = revenue - cost
    margin = left / revenue * 100 if revenue else None
    break_even = (cost / roasted).quantize(Decimal("0.01"), rounding=ROUND_CEILING)
    return DeliveryPrice(green_kg, beans, bags, cartons, packaging, revenue, cost, left, margin, break_even)


def cash_out_rows(dates, result, bag_rate, carton_rate, courier, test, historical, setup):
    recurring = (
        ("Green beans", result.beans, BLUEBELL_TERMS, "0"),
        ("1 kg bags", result.bags * Decimal(str(bag_rate)), BAG_TERMS, "0.20"),
        ("Shipping cartons", result.cartons * Decimal(str(carton_rate)), CARTON_TERMS, "0.20"),
        ("Courier (fixed per delivery)", courier, COURIER_TERMS, "0.20"),
    )
    rows = []
    for index, day in enumerate(dates, 1):
        for name, amount, source, vat in recurring:
            if amount == 0:
                continue
            estimate = historical and not test and not name.startswith("Courier")
            rows.append({
                "delivery": index, "date": day + timedelta(days=30) if estimate else None,
                "description": name, "amount": None if amount is None else
                (Decimal(str(amount)) * (1 + Decimal("0" if test else vat))).quantize(Decimal("0.01")),
                "source": "Illustrative test inputs" if test else source,
                "status": "Assumed: supplier bills on delivery day + 30 days" if estimate else "Payment date unknown",
            })
    if setup:
        rows.append({"delivery": None, "date": None, "description": "One-off setup",
                     "amount": Decimal(str(setup)).quantize(Decimal("0.01")),
                     "source": "Maya’s entered setup cost", "status": "Payment date unknown"})
    return rows


class ClosingBalance(NamedTuple):
    date: date
    amount: Decimal
    file: Path
    row: int
    description: str


class CashEvent(NamedTuple):
    date: date
    description: str
    amount: Decimal
    source: str


class ForecastDay(NamedTuple):
    date: date
    opening: Decimal
    closing: Decimal
    events: list[CashEvent]


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


def pounds(value):
    return f"-£{abs(value):,.2f}" if value < 0 else f"£{value:,.2f}"


def day_label(value):
    return f"{value.day} {value:%B %Y}"


def latest_closing_balance(bank_dir):
    closings = []
    for file in sorted(bank_dir.glob("*.csv")):
        with file.open(newline="", encoding="utf-8-sig") as source:
            rows = csv.DictReader(source)
            entries = []
            for row in rows:
                if not row["Transaction Date"] or not row["Balance"]:
                    continue
                day = datetime.strptime(row["Transaction Date"], "%d/%m/%Y").date()
                entries.append(ClosingBalance(day, money(row["Balance"]), file, rows.line_num,
                                              row["Transaction Description"]))
        if entries:
            closings.append(max(entries, key=lambda item: (item.date, item.row)))
    if not closings:
        raise ValueError("No closing balance was found in the bank CSVs.")
    return max(closings, key=lambda item: (item.date, item.file.name))


def daily_balances(opening, start, end, events):
    grouped = defaultdict(list)
    for event in events:
        if event.date < start:
            raise ValueError(f"{event.description} falls before the forecast start.")
        grouped[event.date].append(event)
    final_day = max([end, *grouped])
    result = []
    while start <= final_day:
        transactions = grouped[start]
        closing = opening + sum(event.amount for event in transactions)
        result.append(ForecastDay(start, opening, closing, transactions))
        opening, start = closing, start + timedelta(days=1)
    return result


def seed_baseline():
    estimate = "Estimate"
    return [
        (date(2026, 12, 9), "Bluebell green coffee bill", -4324.00,
         "bluebell_coffee_imports_BCI-5549.pdf: £4,324 total payable, due 9 Dec", "Invoice due date"),
        (date(2026, 12, 21), "Pilgrim Coffee House LCR-1261", 2248.80,
         "LCR-1261.pdf: £2,248.80 total due, due 21 Dec", "Invoice due date"),
        (date(2026, 12, 21), "Tulse Hill Roost LCR-1265", 1157.80,
         "LCR-1265.pdf: £1,157.80 total due, due 21 Dec", "Invoice due date"),
        (date(2026, 12, 27), "Pilgrim Coffee House LCR-1275", 1660.50,
         "LCR-1275.pdf: £1,660.50 total due, due 27 Dec", "Invoice due date"),
        *(
            entry
            for year, month in ((2026, 12), (2027, 1), (2027, 2), (2027, 3))
            for entry in (
                (date(year, month, 1), "Stockwell Arches rent", -2200.00,
                 "2026-11.csv row 6: £2,200; SA-RENT-202611.pdf: standing order on 1st", estimate),
                (date(year, month, 22), "HMRC payroll tax", -673.12,
                 "2026-11.csv row 49: £673.12 HMRC PAYE NIC debit", estimate),
                (date(year, month, monthrange(year, month)[1]), "Net wages", -3826.88,
                 "2026-11.csv rows 74–75: £1,985.44 + £1,841.44 salary debits", estimate),
            )
        ),
    ]


def forecast_summary(days, minimum):
    lowest = min(days, key=lambda day: day.closing)
    return {
        "lowest": lowest.closing,
        "date": lowest.date,
        "days_below": sum(day.closing < minimum for day in days),
    }


def pricing_payment_events(rows, start):
    dated, omitted = [], []
    for row in rows:
        day, amount = row["date"], row["amount"]
        delivery = row["delivery"]
        label = f"Delivery {delivery}" if delivery else "One-off"
        description = f"{label}: {row['description']}"
        if day is None or amount is None or day < start:
            omissions = []
            if day is None:
                omissions.append("date unknown")
            elif day < start:
                omissions.append("date precedes forecast start")
            if amount is None:
                omissions.append("amount unknown")
            omitted.append(f"{description} ({', '.join(omissions)}) — {row['source']}")
        else:
            dated.append((delivery, CashEvent(day, description, -money(amount),
                                              f"{row['status']} · {row['source']}")))
    return dated, omitted


def pre_receipt_payments(payments, receipt_date):
    return [(index, event) for index, event in payments if event.date < receipt_date]


def supplier_spend(payments):
    return -sum((event.amount for _, event in payments), Decimal(0))


def repeat_funding_review(opening, start, end, minimum, baseline, order_events, dated):
    first_orders = order_events[:2]
    common_costs = [event for index, event in dated if index in (None, 1)]
    first_days = daily_balances(opening, start, end, baseline + first_orders + common_costs)
    repeat_days = daily_balances(opening, start, end, baseline + order_events + [event for _, event in dated])
    if len(order_events) <= 2:
        return first_days, repeat_days, None
    first_receipt = first_orders[1].date
    extra_costs = [event for event in order_events[2::2] if event.amount < 0]
    extra_costs += [event for index, event in dated if index not in (None, 1) and event.amount < 0]
    for first, repeat in zip(first_days, repeat_days):
        if repeat.date >= first_receipt:
            break
        payments = [event for event in extra_costs if event.date <= repeat.date]
        if payments and repeat.closing < minimum and repeat.closing < first.closing:
            shortfall = minimum - repeat.closing
            first_shortfall = max(Decimal(0), minimum - first.closing)
            return first_days, repeat_days, {
                "date": repeat.date, "balance": repeat.closing, "first_balance": first.closing,
                "shortfall": shortfall, "first_shortfall": first_shortfall,
                "worsening": shortfall - first_shortfall, "first_receipt": first_receipt,
                "payments": [event for day in repeat_days if day.date <= repeat.date
                             for event in day.events if event.amount < 0],
                "extra_costs": payments,
            }
    return first_days, repeat_days, None
