import csv
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple

import pandas as pd
import streamlit as st


RECORDS = Path(__file__).resolve().parents[1] / "clients" / "larkhall"
BASELINE = "Business as usual"
MINIMUM = "Minimum cash buffer"
TERMS_DAYS = 60
DATE = "Date"
DESCRIPTION = "Description"
AMOUNT = "Cash amount (£)"
SOURCE = "Source"
STATUS = "Status"
ORDER = "Delivery"
COST_DATE = "Cost paid on"
COST = "Cost paid (£)"
INVOICE_DATE = "Invoice date"
INVOICE = "Invoice value (£)"
PAYMENT = "Payment date override"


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


def to_editor(rows, columns, dates):
    frame = pd.DataFrame(rows, columns=columns)
    for column in dates:
        frame[column] = pd.to_datetime(frame[column])
    return frame


def editable_date(label, start, help_text=None):
    return st.column_config.DateColumn(label, format="DD MMM YYYY", min_value=start, help=help_text)


def baseline_events(frame, start):
    events = []
    for number, row in enumerate(frame.dropna(how="all").to_dict("records"), 1):
        description = row[DESCRIPTION]
        if pd.isna(row[DATE]) or pd.isna(row[AMOUNT]) or pd.isna(description) or not description.strip():
            raise ValueError(f"Business-as-usual row {number} needs a date, description and amount.")
        day = pd.Timestamp(row[DATE]).date()
        if day < start:
            raise ValueError(f"Business-as-usual row {number} is dated before the forecast starts.")
        source = row[SOURCE] if pd.notna(row[SOURCE]) and row[SOURCE] else "Manual input"
        status = row[STATUS] if pd.notna(row[STATUS]) and row[STATUS] else "Estimate"
        events.append(CashEvent(day, description, money(row[AMOUNT]), f"{status} · {source}"))
    return events


def steamline_events(frame, start, terms_days):
    events = []
    for number, row in enumerate(frame.dropna(how="all").to_dict("records"), 1):
        required = (COST_DATE, COST, INVOICE_DATE, INVOICE)
        if any(pd.isna(row[column]) for column in required):
            raise ValueError(f"Steamline row {number} needs a cost, cost date, invoice value and invoice date.")
        name = row[ORDER] if pd.notna(row[ORDER]) and row[ORDER] else f"Delivery {number}"
        cost_date = pd.Timestamp(row[COST_DATE]).date()
        invoice_date = pd.Timestamp(row[INVOICE_DATE]).date()
        if min(cost_date, invoice_date) < start or row[COST] < 0 or row[INVOICE] < 0:
            raise ValueError(f"{name}: dates must be on or after forecast start and amounts must be nonnegative.")
        overridden = pd.notna(row[PAYMENT])
        due = pd.Timestamp(row[PAYMENT]).date() if overridden else invoice_date + timedelta(days=terms_days)
        if due < invoice_date:
            raise ValueError(f"{name}: expected payment cannot precede the invoice date.")
        source = "Manually entered payment date" if overridden else f"Invoice {day_label(invoice_date)} + {terms_days} calendar days"
        events.extend((
            CashEvent(cost_date, f"{name}: Steamline cost paid", -money(row[COST]), "Delivery assumption / manual input"),
            CashEvent(due, f"{name}: Steamline invoice paid", money(row[INVOICE]), source),
        ))
    return events


def shift_receipts(events, difference):
    return [
        event._replace(date=event.date + timedelta(days=difference),
                       source=f"{event.source} · shifted by {difference:+d} days")
        if index % 2 and difference else event
        for index, event in enumerate(events)
    ]


def forecast_summary(days, minimum):
    lowest = min(days, key=lambda day: day.closing)
    return {
        "lowest": lowest.closing,
        "date": lowest.date,
        "days_below": sum(day.closing < minimum for day in days),
    }


def costs_overlap(events, payments=None):
    deliveries = list(zip(events[::2], events[1::2]))
    costs = [(index, cost) for index, (cost, _) in enumerate(deliveries, 1) if cost.amount < 0]
    costs.extend((index, cost) for index, cost in (payments or ()) if index is not None and cost.amount < 0)
    return any(
        cost.date <= other_cost.date <= receipt.date
        for index, cost in costs if (receipt := deliveries[index - 1][1]).amount > 0
        for other_index, other_cost in costs if index != other_index
    )


def show_receipt_comparison(original_events, revised_events):
    receipts = list(zip(original_events[1::2], revised_events[1::2]))
    if not receipts:
        return
    st.subheader("Compare Steamline receipt dates")
    selected = st.selectbox(
        "Inspect a Steamline receipt", range(len(receipts)),
        format_func=lambda index: f"{index + 1}. {receipts[index][0].description} · {pounds(receipts[index][0].amount)}",
    )
    original, revised = receipts[selected]
    cash_table([
        original._replace(description="Original receipt"),
        revised._replace(description="Revised receipt"),
    ])


def cash_table(events):
    st.dataframe(
        [{DATE: day_label(event.date), DESCRIPTION: event.description, AMOUNT: pounds(event.amount),
          SOURCE: event.source} for event in events],
        hide_index=True,
    )


def show_shortfall(scenario, days, minimum):
    lowest = min(days, key=lambda day: day.closing)
    if lowest.closing >= minimum:
        return
    first_breach = next(day for day in days if day.closing < minimum)
    st.warning(f"{scenario}: {pounds(minimum - lowest.closing)} below the minimum on {day_label(lowest.date)}.")
    with st.expander(f"What caused the shortfall? · {scenario}"):
        affected_days = [first_breach] if first_breach == lowest else [first_breach, lowest]
        for day in affected_days:
            reason = "First below minimum" if day == first_breach else "Lowest balance"
            st.markdown(f"**{reason} — {day_label(day.date)}:** "
                        f"{pounds(day.opening)} opening → {pounds(day.closing)} closing.")
            if day.events:
                cash_table(day.events)
            else:
                st.caption("No cash moved that day; the balance was already below the minimum.")
        prior = [event for day in days if day.date < lowest.date for event in day.events]
        if prior:
            st.markdown("**Earlier movements that built up to the lowest balance**")
            cash_table(prior)


def show_schedule_evidence(evidence):
    if not evidence:
        return
    with st.expander("Offer evidence · cadence, terms and payment clock", expanded=True):
        for item in (evidence["original"], evidence["follow_up"]):
            if item:
                st.write(f"{item['frequency']} — “{item['quote']}” · {item['source']} · {item['status']}")
        for term in evidence["terms"]:
            st.write(f"{term['days']} days — “{term['quote']}” · Clock: “{term['clock']}” · "
                     f"{term['source']} · {term['status']}")
        if evidence["record_dates"]:
            st.write("Enquiry dates: " + " · ".join(evidence["date_quotes"]))
        if evidence["question"]:
            st.write(f"Open question: {evidence['question']}")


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


def show_repeat_comparison(terms, first, repeat, minimum, alert):
    with st.expander(f"One delivery vs. planned deliveries · {terms} days", expanded=True):
        for name, series in (("First delivery only", first), ("Planned deliveries", repeat)):
            summary = forecast_summary(series, minimum)
            st.write(f"**{name}:** lowest {pounds(summary['lowest'])} on {day_label(summary['date'])}; "
                     f"{summary['days_below']} days below the buffer.")
        if not alert:
            st.caption("No additional daily cash-buffer breach caused by repeat costs before the first receipt "
                       "was found in the modelled payments.")
            return
        st.error(f"Needs Fiona’s review · {day_label(alert['date'])}: projected balance "
                 f"{pounds(alert['balance'])}, {pounds(alert['shortfall'])} below the buffer.")
        st.write(f"First delivery only on that date: {pounds(alert['first_balance'])}; "
                 f"repeat deliveries worsen the shortfall by {pounds(alert['worsening'])}. "
                 f"The first receipt is expected on {day_label(alert['first_receipt'])}.")
        st.markdown("**Repeat payments responsible for the deterioration**")
        cash_table(alert["extra_costs"])
        st.markdown("**All payments contributing to the projected balance by this date**")
        cash_table(alert["payments"])


def main():
    st.set_page_config(page_title="Forecast the cash gap", page_icon="☕", layout="wide")
    st.title("Forecast the cash gap")
    st.write("Compare how low the bank balance could go and how long it could stay below your buffer.")
    st.session_state.pop("steamline_cash_forecast", None)
    st.caption("GBP actual cash: use amounts inclusive of any payable VAT, as on the bank statement or invoice. "
               "This is a cash forecast, not an ex-VAT profit calculation; add VAT settlements when known.")
    demo = st.radio("Forecast inputs", ["Larkhall records", "Illustrative repeat-delivery test case"],
                    horizontal=True) == "Illustrative repeat-delivery test case"
    if demo:
        close = ClosingBalance(date(2027, 1, 4), Decimal(12000), Path("Illustrative test case"), 0, "")
        st.info("Illustrative test: £12,000 opening, £3,000 cash buffer, £4,000 first batch on 5 January, "
                "£3,000 payroll on 25 January, and an optional £4,000 second batch on 5 February. "
                "Receipt amounts are illustrative and no Steamline cash arrives before the second batch.")
    else:
        try:
            close = latest_closing_balance(RECORDS / "bank")
        except ValueError as error:
            st.error(f"{error} Add the latest Larkhall bank CSV in `clients/larkhall/bank/`.")
            return

    start = close.date + timedelta(days=1)
    start_col, min_col, end_col = st.columns(3)
    start_col.metric("Bank closing balance", pounds(close.amount))
    start_col.caption(f"Illustrative opening on {day_label(start)}." if demo else
                      f"{day_label(close.date)} · {close.file.name}, CSV row {close.row} (header is row 1): "
                      f"{close.description}. Forecast starts {day_label(start)}.")
    minimum = money(min_col.number_input("Minimum cash to keep (£)", min_value=0.0, step=100.0,
                                        value=3000.0 if demo else 4000.0, key=f"forecast_buffer_{demo}"))
    horizon = end_col.date_input("Forecast through (at least)", value=max(start, date(2027, 3, 31)), min_value=start)
    results = st.container()

    st.header("Business-as-usual cash movements")
    st.caption("Edit or add rows: receipts are positive, payments are negative. Invoice due dates are expected cash dates, "
               "not guarantees. Wages, rent and payroll tax repeat as estimates. This is not a complete forecast: "
               "later trading receipts, other suppliers, VAT settlements and other bills should be added as known.")
    historical_seeds = [(date(2027, 1, 25), "Payroll", -3000.0, "Illustrative test case", "Assumption")] if demo else (
        sorted((row for row in seed_baseline() if row[0] >= start), key=lambda row: row[0])
    )
    base = st.data_editor(
        to_editor(historical_seeds, [DATE, DESCRIPTION, AMOUNT, SOURCE, STATUS], [DATE]),
        num_rows="dynamic", hide_index=True, key="demo_baseline_inputs" if demo else "baseline_inputs",
        column_config={DATE: editable_date(DATE, start),
                       AMOUNT: st.column_config.NumberColumn(AMOUNT, format="%.2f")},
    )
    st.header("Steamline deliveries")
    schedule = None if demo else st.session_state.get("steamline_schedule_evidence")
    show_schedule_evidence(schedule)
    original_days = st.session_state.get("steamline_confirmed_payment_days", TERMS_DAYS)
    scenario = st.session_state.get("steamline_payment_scenario")
    selected_days = scenario["days"] if scenario else 90
    revised_days = st.number_input("Revised payment term (calendar days after invoice)", min_value=0,
                                   value=selected_days, step=1, key=f"forecast_payment_days_{selected_days}")
    st.caption(f"Original: {original_days} days from invoice · 2026-12-01_1830_fwd_steamline_supply.eml. "
               "An override sets the original receipt date; the revised date shifts it by the change in terms.")
    if scenario and revised_days == selected_days:
        label = " · Illustrative demo" if scenario["sample"] else ""
        st.caption(f"Applied from Offer · Reported by Maya · Proposed by Steamline · Not agreed{label}")
    else:
        st.caption("Manual scenario · Not agreed")
    plan = None if demo else st.session_state.get("steamline_cash_out")
    current_schedule = {key: schedule[key] for key in ("original", "demo_dates", "record_dates")} if schedule else None
    if plan and plan["schedule"] != current_schedule:
        st.warning("The Offer delivery plan has changed. Reopen Pricing to update its cash payments.")
        plan = None
    use_pricing = plan and st.checkbox("Use dated cash payments from Pricing", value=True)
    dates = (schedule["record_dates"] or schedule["demo_dates"]) if schedule else None
    cadence = schedule["original"] if schedule else None
    if dates is None:
        first_invoice = max(start, date(2027, 1, 11))
        dates = (first_invoice,) if cadence and cadence["frequency"] == "One-off" else (
            first_invoice, first_invoice + timedelta(days=(cadence["interval"] if cadence else None) or 7),
        )
    if demo:
        dates = (start, date(2027, 2, 5)) if st.checkbox("Include second batch in test case", value=True) else (start,)
    dated, omitted = pricing_payment_events(plan["rows"], start) if use_pricing else ([], [])
    supplier_events = [event for _, event in dated]
    if use_pricing:
        dates = plan["dates"]
        st.caption("Using Pricing's delivery plan and dated supplier payments. The receipt rows below use Pricing’s "
                   "zero-rated selling price and assume invoicing on delivery; edit invoice dates and values here if needed.")
        if omitted:
            with st.expander("Incomplete cash forecast · Pricing payments not plotted", expanded=True):
                for item in omitted:
                    st.warning(item)
    else:
        st.caption("Starting order amounts are illustrative. Invoices are assumed raised on delivery; edit receipts "
                   "and costs here. Enter costs and invoice values as positive amounts.")
    st.caption("Delivery dates and count are assumptions unless explicitly sourced in the Offer evidence.")
    orders = st.data_editor(
        to_editor(
            [(f"Delivery {index}", day, 0.0 if use_pricing else 4000.0 if demo else 6000.0,
              day, float(plan["revenue"]) if use_pricing else 8000.0, None)
             for index, day in enumerate(dates, 1)],
            [ORDER, COST_DATE, COST, INVOICE_DATE, INVOICE, PAYMENT],
            [COST_DATE, INVOICE_DATE, PAYMENT],
        ),
        num_rows="fixed" if use_pricing else "dynamic", hide_index=True,
        key="steamline_pricing_inputs" if use_pricing else "demo_steamline_inputs" if demo else "steamline_inputs",
        column_order=[ORDER, INVOICE_DATE, INVOICE, PAYMENT] if use_pricing else None,
        disabled=[ORDER, COST_DATE, COST] if use_pricing else False,
        column_config={
            COST_DATE: editable_date(COST_DATE, start), INVOICE_DATE: editable_date(INVOICE_DATE, start),
            PAYMENT: editable_date("Original payment date override", start,
                                   "Blank uses invoice date plus the original payment term."),
            COST: st.column_config.NumberColumn(COST, min_value=0.0, format="%.2f"),
            INVOICE: st.column_config.NumberColumn(INVOICE, min_value=0.0, format="%.2f"),
        },
    )

    try:
        baseline = baseline_events(base, start)
        original_events = steamline_events(orders, start, original_days)
        revised_events = shift_receipts(original_events, revised_days - original_days)
        invoice_dates = orders.dropna(how="all")[INVOICE_DATE]
        if any(receipt.date < pd.Timestamp(invoice_date).date()
               for receipt, invoice_date in zip(revised_events[1::2], invoice_dates)):
            raise ValueError("A revised receipt falls before its invoice date. Check the original date override.")
    except ValueError as error:
        results.error(str(error))
        return

    end = max([horizon, *(event.date for event in baseline + original_events + revised_events + supplier_events)])
    base_days = daily_balances(close.amount, start, end, baseline)
    first_original, original_forecast, original_alert = repeat_funding_review(
        close.amount, start, end, minimum, baseline, original_events, dated,
    )
    first_revised, revised_forecast, revised_alert = repeat_funding_review(
        close.amount, start, end, minimum, baseline, revised_events, dated,
    )
    original_label = f"Original offer · {original_days} days"
    revised_label = f"Revised offer · {revised_days} days"
    comparisons = (
        (BASELINE, base_days, forecast_summary(base_days, minimum)),
        (original_label, original_forecast, forecast_summary(original_forecast, minimum)),
        (revised_label, revised_forecast, forecast_summary(revised_forecast, minimum)),
    )
    st.session_state["steamline_cash_forecast"] = {
        "delivery_count": len(original_events) // 2,
        "buffer": minimum,
        "terms": {
            original_days: {**comparisons[1][2], "overlap": costs_overlap(original_events, dated)},
            revised_days: {**comparisons[2][2], "overlap": costs_overlap(revised_events, dated)},
        },
        "review": {days: alert for days, alert in ((original_days, original_alert), (revised_days, revised_alert)) if alert},
        "assumptions": [
            "Illustrative opening, supplier amounts, invoice dates and receipts." if demo else
            "Baseline is partial; verify payroll, supplier payments, and any missing receipts or bills.",
            "Invoice dates and customer receipts are projected. A daily forecast does not establish intraday funding.",
            *omitted,
        ],
        "opening_source": ("Illustrative test case" if demo else f"{close.file.name}, CSV row {close.row}"),
        "scenario_id": sha256(repr((close, minimum, end, baseline, original_events, revised_events,
                                   dated, omitted, schedule)).encode()).hexdigest(),
    }

    with results:
        st.header("Daily closing balance")
        st.caption("Projections use the entries below. The starting baseline is partial, and Steamline order values are estimates.")
        if omitted:
            st.warning("Incomplete forecast: some supplier costs from Pricing have no usable amount or date and are not plotted.")
        st.caption("Days below buffer count daily closes strictly below the buffer over the same dates for all scenarios.")
        cards = st.columns(3)
        for card, (label, days, summary) in zip(cards, comparisons):
            card.metric(f"{label} · lowest", pounds(summary["lowest"]))
            card.caption(f"{day_label(summary['date'])} · Ends at {pounds(days[-1].closing)} on {day_label(end)}.")
            card.markdown(f"**Days below buffer: {summary['days_below']}**")
        chart = pd.DataFrame({
            DATE: [day.date for day in base_days],
            **{label: [float(day.closing) for day in days] for label, days, _ in comparisons},
            MINIMUM: float(minimum),
        })
        chart[DATE] = pd.to_datetime(chart[DATE])
        st.line_chart(chart, x=DATE, y=[BASELINE, original_label, revised_label, MINIMUM],
                      y_label="Closing balance (£)", height=305,
                      color=["#146d65", "#315b9b", "#bc481a", "#747b88"])
        if original_events:
            st.caption("The original and revised lines can overlap until the first receipt changes.")
            show_receipt_comparison(original_events, revised_events)
        if len(original_events) > 2:
            st.subheader("Can Maya fund another batch before the first receipt?")
            show_repeat_comparison(original_days, first_original, original_forecast, minimum, original_alert)
            if revised_days != original_days:
                show_repeat_comparison(revised_days, first_revised, revised_forecast, minimum, revised_alert)
            if original_alert or revised_alert:
                st.caption(f"Opening evidence: {st.session_state['steamline_cash_forecast']['opening_source']}. "
                           "Payment sources are listed above. Invoices and receipt dates are projected.")
                st.caption("In the full app, open Negotiate payment terms to review this scenario with Fiona.")
        for label, days, _ in comparisons:
            show_shortfall(label, days, minimum)

    if original_events:
        st.subheader("Expected Steamline cash movements")
        st.caption("Original schedule. Supplier and other delivery costs are unchanged in the revised schedule.")
        cash_table(sorted((original_events[1::2] if use_pricing else original_events) + supplier_events,
                          key=lambda event: event.date))
    if demo:
        return
    with st.expander("Download the bank and baseline evidence"):
        for file in (
            close.file,
            RECORDS / "bills" / "stockwell_arches_SA-RENT-202611.pdf",
            RECORDS / "bills" / "bluebell_coffee_imports_BCI-5549.pdf",
            *(RECORDS / "sales-invoices" / f"{number}.pdf" for number in ("LCR-1261", "LCR-1265", "LCR-1275")),
        ):
            if file.is_file():
                st.download_button(f"Download {file.name}", file.read_bytes(),
                                   mime="text/csv" if file.suffix == ".csv" else "application/pdf")


if __name__ == "__main__":
    main()
