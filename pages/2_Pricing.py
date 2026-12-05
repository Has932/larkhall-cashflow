from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING
from hashlib import sha256
from math import ceil
from pathlib import Path
from typing import NamedTuple

import pandas as pd
import streamlit as st


RECORDS = Path(__file__).resolve().parents[1] / "clients" / "larkhall"
CASH_DATE = "Pay on"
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


def evidence(path, line):
    file = RECORDS / path
    st.caption(f"{file.name} — {line}")
    if file.is_file():
        st.download_button(
            f"Download {file.name}", file.read_bytes(), mime="application/pdf", key=path,
        )


def pricing_number(label, *, key, value, **kwargs):
    saved_key = f"pricing_saved_{key}"

    def save():
        st.session_state[saved_key] = st.session_state[key]

    return st.number_input(label, key=key, value=st.session_state.get(saved_key, value),
                           on_change=save, **kwargs)


def show_payment_timing():
    original = st.session_state.get("steamline_confirmed_payment_days", 60)
    scenario = st.session_state.get("steamline_payment_scenario")
    applied = scenario["days"] if scenario else original
    st.header("Payment timing")
    left, right = st.columns(2)
    left.markdown(f"**Original enquiry:** {original} days from invoice")
    left.caption("Priya’s forwarded enquiry · 2026-12-01_1830_fwd_steamline_supply.eml")
    revised = right.number_input("Revised scenario (days from invoice)", min_value=0,
                                 value=applied, step=1, key=f"pricing_payment_days_{applied}")
    if scenario and revised == applied:
        label = " · Illustrative demo" if scenario["sample"] else ""
        right.caption(f"Applied from Offer · Reported by Maya · Proposed by Steamline · Not agreed{label}")
    elif revised != original:
        right.caption("Manual scenario · Not agreed")

    difference = revised - original
    if difference > 0:
        st.write(f"You earn the same amount per delivery, but you wait another {difference} days for the cash.")
    elif difference < 0:
        st.write(f"You earn the same amount per delivery, but you receive the cash {-difference} days sooner.")
    else:
        st.caption("Payment timing does not change revenue, costs or margin per delivery.")
    return original, revised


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


def payment_before_receipt(payment_date, invoice_date, days):
    if payment_date is None:
        return "Unknown"
    receipt = invoice_date + timedelta(days=days)
    if payment_date == receipt:
        return "Same day — check order of payments"
    return "Yes (projected)" if payment_date < receipt else "No (projected)"


def show_cash_out(result, bag_rate, carton_rate, courier, test, original, revised):
    st.header("Cash payments by delivery")
    schedule = st.session_state.get("steamline_schedule_evidence")
    dates = (schedule["record_dates"] or schedule["demo_dates"]) if schedule else None
    cadence = schedule["original"] if schedule else None
    if dates:
        if schedule["record_dates"]:
            st.caption("Delivery dates from the enquiry. Invoices are assumed raised on delivery.")
        else:
            st.caption("Delivery dates and count: Offer demo assumptions. Invoices are assumed raised on delivery.")
    else:
        first = st.date_input("Assumed first delivery and invoice date", value=date(2027, 1, 11))
        count = 1 if cadence and cadence["frequency"] == "One-off" else st.number_input(
            "Deliveries to model (assumption)", min_value=1, max_value=52, value=2,
        )
        interval = cadence["interval"] if cadence else None
        if interval is None:
            interval = st.number_input("Days between deliveries (assumption)", min_value=1, max_value=365, value=7)
        dates = tuple(first + timedelta(days=i * interval) for i in range(count))
        if cadence:
            st.caption(f"Offer cadence: {cadence['frequency']} — “{cadence['quote']}”. {cadence['status']}.")
    st.caption("Cash estimates include VAT (20% on packaging and the courier estimate; beans and roasted coffee are zero-rated). "
               "Per-batch amounts assume purchasing only what the batch uses. Replace them if billed in bulk or on different terms.")
    historical = not test and st.checkbox("Estimate dates using historical supplier terms (assumption)", value=True,
                                          help="For Bluebell and Pressmark only: assume supplier invoice on the delivery date and 30 days to pay.")
    setup = st.number_input("One-off setup cost including VAT (£)", min_value=0.0, value=0.0)
    rows = cash_out_rows(dates, result, bag_rate, carton_rate, courier, test, historical, setup)
    frame = pd.DataFrame([{
        "Applies to": f"Delivery {row['delivery']}" if row["delivery"] else "Once",
        "Cost": row["description"], "Cash out (£)": float(row["amount"]) if row["amount"] is not None else None,
        CASH_DATE: row["date"], "Amount / timing evidence": row["source"], "Date basis": row["status"],
    } for row in rows], columns=["Applies to", "Cost", "Cash out (£)", CASH_DATE, "Amount / timing evidence", "Date basis"])
    frame[CASH_DATE] = pd.to_datetime(frame[CASH_DATE])
    frame["Cash out (£)"] = frame["Cash out (£)"].astype(float)
    st.caption("Edit cash amounts and payment dates when you know the actual Steamline-related supplier bill. "
               "Historical due dates are evidence for the estimate, not future payment dates.")
    table_id = sha256(repr((dates, frame["Cost"].tolist(), test, historical)).encode()).hexdigest()[:16]
    edited = st.data_editor(
        frame, hide_index=True, key=f"pricing_cash_out_{table_id}",
        disabled=["Applies to", "Cost", "Amount / timing evidence", "Date basis"],
        column_config={CASH_DATE: st.column_config.DateColumn(format="DD MMM YYYY"),
                       "Cash out (£)": st.column_config.NumberColumn(min_value=0.0, format="%.2f")},
    )
    comparison = []
    for row, entered in zip(rows, edited.to_dict("records")):
        entered_date = pd.Timestamp(entered[CASH_DATE]).date() if pd.notna(entered[CASH_DATE]) else None
        entered_amount = Decimal(str(entered["Cash out (£)"])).quantize(Decimal("0.01")) if pd.notna(entered["Cash out (£)"]) else None
        if entered_date != row["date"]:
            row.update(date=entered_date, status="Payment date entered by Maya" if entered_date else "Payment date unknown")
        if entered_amount != row["amount"]:
            row.update(amount=entered_amount, source=f"Amount entered by Maya · {row['source']}")
        invoice_date = dates[(row["delivery"] or 1) - 1]
        comparison.append({
            "Applies to": f"Delivery {row['delivery']}" if row["delivery"] else "Once (compared with first receipt)",
            "Cost": row["description"], "Date status": row["status"], "Pay on": row["date"],
            f"Before original receipt ({original} days)?": payment_before_receipt(row["date"], invoice_date, original),
            f"Before revised receipt ({revised} days)?": payment_before_receipt(row["date"], invoice_date, revised),
        })
    if comparison:
        st.dataframe(comparison, hide_index=True)
    for index, day in enumerate(dates, 1):
        batch = [row for row in rows if row["delivery"] == index]
        total = sum(row["amount"] for row in batch if row["amount"] is not None)
        st.caption(f"Delivery {index} · {day:%d %b %Y} · £{total:,.2f} in known or estimated batch payments "
                   f"(excludes missing amounts and one-off costs).")
    if any(row["amount"] is None or row["date"] is None for row in rows):
        st.warning("Fiona: confirm missing supplier amounts or due dates before relying on the cash forecast. "
                   "Payments without an amount or date cannot be placed on the timeline.")
    st.session_state["steamline_cash_out"] = {
        "dates": dates, "revenue": result.revenue, "rows": rows,
        "schedule": {key: schedule[key] for key in ("original", "demo_dates", "record_dates")} if schedule else None,
    }


def main():
    st.set_page_config(page_title="Price the order", page_icon="☕", layout="wide")
    st.title("Price the order")
    st.write("Estimate the cost and lowest selling price for one Steamline delivery.")
    st.caption("All prices, costs and results are in GBP excluding VAT. The wholesale roasted coffee line is zero-rated.")
    example = st.radio("Input set", ["Larkhall records", "Illustrative test case"], horizontal=True,
                       index=int(st.session_state.get("pricing_test_mode", False)))
    test = example == "Illustrative test case"
    st.session_state["pricing_test_mode"] = test
    if test:
        st.info("Illustrative test only: 20 kg roasted at £15/kg, 80% yield, £6/kg green beans, £10 packaging and £20 delivery.")
    else:
        st.info("Steamline has not agreed a price or a quantity per delivery. The starting values are editable comparisons, not a quote.")

    st.header("One delivery")
    order, materials, freight = st.columns(3)
    with order:
        quantity = pricing_number("Roasted coffee ordered (kg)", min_value=0.01,
                                   value=20.0 if test else 28.0, key=f"quantity_{test}")
        price = pricing_number("Proposed selling price (£/kg roasted)", min_value=0.0,
                                value=15.0 if test else 19.50, key=f"price_{test}")
        if not test:
            evidence("sales-invoices/LCR-1265.pdf",
                     "Tulse Hill Roost, 21 Nov 2026: Arch Rival Espresso Blend (1 kg), 28 kg at £19.50/kg (0% VAT). Historical comparison.")
        roast_yield = pricing_number("Roast yield (%)", min_value=0.1, max_value=100.0,
                                     value=80.0, key=f"roast_yield_{test}")
        st.caption("Assumption until confirmed: roasted kg as a share of green kg.")
    with materials:
        bean_rate = pricing_number("Green beans (£/kg green)", min_value=0.0,
                                    value=6.0 if test else 8.0, key=f"bean_rate_{test}")
        if not test:
            evidence("bills/bluebell_coffee_imports_BCI-5478.pdf",
                     "Colombia Huila Washed Excelso: 760 kg at £8.00/kg (0% VAT). Proxy, not a confirmed Arch Rival blend cost.")
            evidence("price-lists/Bluebell_Price_List_2026_H2.pdf",
                     "BB-COL-WSH: £8.00/kg through Dec 2026. No January rate confirmed.")
        bag_rate = pricing_number("Packaging (£ per 1 kg bag)", min_value=0.0, format="%.3f",
                                   step=0.001, value=0.50 if test else 0.214, key=f"bag_rate_{test}")
        if not test:
            evidence("bills/pressmark_packaging_PM-2026-1018.pdf",
                     "1 kg Matte Kraft Valve Coffee Bags: £214 ex VAT per 1,000 (£0.214 each).")
            evidence("price-lists/Pressmark_Price_List_2026_H2.pdf",
                     "PM-1KG-VLV: £182 ex VAT per 1,000; model uses the higher observed invoice rate.")
    with freight:
        carton_rate = pricing_number("Packaging (£ per carton)", min_value=0.0,
                                      value=0.0 if test else 0.84, key=f"carton_rate_{test}")
        carton_capacity = pricing_number("Capacity (roasted kg per carton)", min_value=0.01,
                                          value=10.0, key=f"carton_capacity_{test}")
        st.caption("Packing assumption: 1 kg bags and this editable carton capacity.")
        if not test:
            evidence("bills/pressmark_packaging_PM-2026-1120.pdf",
                     "Corrugated Wholesale Shipping Cartons: £84 ex VAT per 100 (£0.84 each).")
        courier = pricing_number("Fixed delivery charge (£ per delivery)", min_value=0.0,
                                  value=20.0 if test else None, key=f"courier_{test}")
        if not test:
            evidence("bills/dashline_couriers_DL-UK-202611.pdf",
                     "UK Wholesale & Online Subscription Parcels, November: £340 ex VAT for one month. No per-delivery rate; enter a Vauxhall quote or estimate.")

    delivery = courier if courier is not None else 0.0
    result = price_delivery(quantity, price, roast_yield, bean_rate, bag_rate, carton_rate,
                            carton_capacity, delivery)

    original, revised = show_payment_timing()

    st.header("Delivery economics")
    if courier is None:
        st.warning("Delivery charge is unknown and excluded. The cost and break-even below are lower bounds for the modelled costs, not a price recommendation.")
    st.caption("Includes green beans, bags, cartons and the entered courier charge. Excludes labour, roast energy, labels and other overheads; add these before treating break-even as a fully loaded price.")
    margin = f"{result.margin:,.1f}%" if result.margin is not None else "—"
    metrics = st.columns(5)
    metrics[0].metric("Revenue", f"£{result.revenue:,.2f}")
    metrics[1].metric("Total included cost", f"£{result.cost:,.2f}")
    metrics[2].metric("Left after included costs", f"£{result.left:,.2f}")
    metrics[3].metric("Margin on included costs", margin)
    metrics[4].metric("Break-even per roasted kg", f"£{result.break_even:,.2f}")

    with st.expander("See the calculations"):
        courier_line = f"£{delivery:,.2f} fixed" if courier is not None else "unknown, excluded"
        st.markdown(
            f"- **Revenue:** {quantity:g} roasted kg × £{price:,.2f}/kg = £{result.revenue:,.2f}.\n"
            f"- **Green coffee:** {quantity:g} kg ÷ {roast_yield:g}% = {result.green_kg:,.2f} green kg; "
            f"× £{bean_rate:,.2f}/kg = £{result.beans:,.2f}.\n"
            f"- **Packaging:** {result.bags} bags × £{bag_rate:,.3f} + "
            f"{result.cartons} cartons × £{carton_rate:,.2f} = £{result.packaging:,.2f}; "
            "bag and carton counts rounded up to whole units.\n"
            f"- **Courier:** {courier_line}.\n"
            f"- **Total included cost:** beans + packaging + included courier = £{result.cost:,.2f}.\n"
            f"- **Left after costs:** £{result.revenue:,.2f} − £{result.cost:,.2f} = £{result.left:,.2f}.\n"
            f"- **Margin:** amount left ÷ revenue × 100 = {margin}; undefined at zero revenue.\n"
            f"- **Break-even:** unrounded included costs ÷ {quantity:g} roasted kg, rounded up to "
            f"the next penny when needed = £{result.break_even:,.2f}/kg."
        )

    show_cash_out(result, bag_rate, carton_rate, courier, test, original, revised)


if __name__ == "__main__":
    main()
