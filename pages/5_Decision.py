import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from larkhall.branding import wordmark
from larkhall.calcs import (
    CashEvent, cash_out_rows, day_label, forecast_summary, latest_closing_balance, money, pounds,
    pre_receipt_payments, price_delivery, pricing_payment_events, repeat_funding_review, seed_baseline, supplier_spend,
)
from larkhall.deal_questions import FREQUENCY_KEY, REPEAT, TRIAL, show_deal_questions
from larkhall.decision_charts import cash_chart, category_spend, payment_timeline, upfront_chart
from larkhall.records import ENQUIRY, MONTHLY_KG, PILGRIM_INVOICES, delivery_frequency, read_enquiry
from larkhall.reviews import fiona_review, load_review, save_review, serialisable_forecast, supporting_downloads


RECORDS = ROOT / "clients/larkhall"
DEMO = "Illustrative £12,000 repeat-delivery example"
TERMS_KEY = "decision_terms"
DEPOSIT_KEY = "decision_deposit"
COMPARISON_KEY = "decision_previous"
SPEND_CHANGE_KEY = "decision_spend_change"


def track_deal_change(state, terms, receipt, frequency, amounts):
    previous = state.get(COMPARISON_KEY)
    state[COMPARISON_KEY] = terms, receipt, frequency, amounts
    if not previous:
        return None, None
    old_terms, old_receipt, old_frequency, old_amounts = previous
    motion_from = old_receipt if terms != old_terms and receipt != old_receipt else None
    prior_bars = old_amounts if frequency != old_frequency and amounts != old_amounts else None
    if prior_bars:
        state[SPEND_CHANGE_KEY] = sum(prior_bars.values()), sum(amounts.values())
    return motion_from, prior_bars


def order_events(invoices, terms, invoice_value, deposit_pct, dated, start, source):
    deposit = money(invoice_value * Decimal(deposit_pct) / 100)
    events = []
    for index, invoice in enumerate(invoices, 1):
        first_cost = min([invoice, *(event.date for batch, event in dated
                                    if batch == index or (batch is None and index == 1))])
        events.extend([
            CashEvent(max(start, first_cost - timedelta(days=1)),
                      f"Delivery {index}: proposed {deposit_pct}% deposit", deposit,
                      "Proposal assumes deposit is received before fulfilment costs; not agreed"),
            CashEvent(invoice + timedelta(days=terms), f"Delivery {index}: Steamline receipt",
                      invoice_value - deposit, f"Estimate: {day_label(invoice)} assumed invoice + {terms} days; {source}"),
        ])
    return events


def show_sources(original, cadence, timing):
    with st.expander("Sources · What did Priya mean by “ten times”?"):
        if original:
            for paragraph in original.split("\n\n"):
                if "ten times" in paragraph or "days from invoice" in paragraph:
                    st.text(paragraph)
            st.download_button("Download forwarded enquiry", (ROOT / ENQUIRY).read_bytes(), ENQUIRY.name)
        else:
            st.warning("The original enquiry is unavailable. Confirm the volume, frequency and payment clock with Priya.")
        totals = []
        for invoice, issued, lines in PILGRIM_INVOICES:
            quantity = sum(kg for _, kg in lines)
            totals.append(quantity)
            path = RECORDS / "sales-invoices" / f"{invoice}.pdf"
            st.write(f"**Pilgrim Coffee House · {invoice} · {issued}: {quantity} kg.** "
                     + "; ".join(f"{name}: {kg} kg" for name, kg in lines))
            if path.is_file():
                st.download_button(f"Download {invoice}.pdf", path.read_bytes(), path.name, key=f"benchmark_{invoice}")
        st.write(f"**Comparison:** {MONTHLY_KG:,} kg/month ÷ ({totals[0]} + {totals[1]}) kg ≈ "
                 f"**{MONTHLY_KG / sum(totals):.1f}×** the coffee on those two invoices. "
                 "Priya does not name the café or the comparison period. These invoices do not establish a weekly pattern.")
        if cadence:
            st.caption(f"Delivery frequency: {cadence['frequency']} · “{cadence['quote']}”.")
        if timing:
            st.caption(f"Applied proposal: “{timing['quote']}” · Reported by Maya · Not agreed.")


def forecast_inputs(demo, plan, dates, basis, opening_source):
    if demo:
        start = date(2027, 1, 5)
        baseline = [CashEvent(date(2027, 1, 25), "Payroll", Decimal(-3000), "Illustrative test case")]
        rows = [
            dict(delivery=index, date=day, description="Batch cost (no category split in example)",
                 amount=Decimal(4000), source="Illustrative test case", status="Assumption")
            for index, day in enumerate(dates, 1)
        ]
        return Decimal(12000), start, "Illustrative test case", baseline, rows, Decimal(8000)
    if basis:
        opening = money(basis["opening"])
        start = date.fromisoformat(str(basis["start"]))
        baseline = [CashEvent(date.fromisoformat(str(day)), label, money(amount), source)
                    for day, label, amount, source in basis["baseline"]]
    else:
        close = latest_closing_balance(RECORDS / "bank")
        opening = close.amount
        start = close.date + timedelta(days=1)
        baseline = [CashEvent(day, label, money(amount), f"{status} · {source}")
                    for day, label, amount, source, status in seed_baseline() if day >= start]
        opening_source = f"{close.file.name}, CSV row {close.row} ({day_label(close.date)})"
    if plan:
        rows = [{**row, "date": date.fromisoformat(row["date"]) if isinstance(row["date"], str) else row["date"]}
                for row in plan["rows"]]
        return opening, start, opening_source, baseline, rows, money(plan["revenue"])
    pricing = price_delivery(28, 19.50, 80, 8, 0.214, 0.84, 10, 0)
    rows = cash_out_rows(dates, pricing, 0.214, 0.84, None, False, True, 0)
    return opening, start, opening_source, baseline, rows, pricing.revenue


def decision_summary(first, repeat, buffer, selected, alert, *, demo=False):
    first_low, repeat_low = first["lowest"], repeat["lowest"]
    def whole(value):
        return pounds(value).removesuffix(".00")
    context = ("after payroll" if demo else f"on {day_label(alert['date'])}") if alert else ""
    sentence = (f"One delivery leaves {whole(alert['first_balance'])} {context}. "
                f"Repeat deliveries leave {whole(alert['balance'])}, "
                f"which is {whole(alert['shortfall'])} below your buffer.") if alert else (
        f"The lowest balance is {whole(first_low)} for one delivery, "
        f"and {whole(repeat_low)} for repeat deliveries."
    )
    if alert and selected == REPEAT:
        subject = "A second delivery" if demo else "Funding repeat deliveries"
        sentence = (f"One delivery leaves {whole(alert['first_balance'])} {context}. "
                    f"{subject} before Steamline pays would leave {whole(alert['balance'])}, "
                    f"which is {whole(alert['shortfall'])} below your buffer.")
    first_fits, repeat_fits = first_low >= buffer, repeat_low >= buffer
    if first_fits == repeat_fits:
        verdict = ("Both scenarios support the same decision on the cash buffer: "
                   + ("both meet it." if first_fits else "neither meets it."))
    elif first_fits:
        verdict = "Only the single delivery meets the buffer on the full timeline."
    else:
        verdict = "Only the repeat schedule meets the buffer on the full timeline."
    return sentence, verdict


def decision_review(alert, inputs, opening_source, buffer, terms, omitted):
    forecast = serialisable_forecast({
        "review": {terms: alert},
        "buffer": buffer,
        "opening_source": opening_source,
        "assumptions": [
            "Invoice dates are assumed. Review the supplier payment dates and whether each batch requires new funding.",
            "The model uses daily closing balances and does not resolve intraday timing.",
            *omitted,
        ],
    })
    review_id = sha256(json.dumps([forecast, inputs], sort_keys=True, default=str).encode()).hexdigest()
    record = load_review(review_id)
    if not record:
        record = dict(status="pending", forecast=forecast, inputs=inputs)
        save_review(review_id, record)
    if st.query_params.get("decision_review") != review_id:
        st.query_params["decision_review"] = review_id
    return fiona_review(review_id, record, ["Offer a single trial", "Ask for different terms", "Turn down the deal"], True)


def main():
    st.set_page_config(page_title="Deal or no deal?", page_icon="☕", layout="wide")
    wordmark()
    st.title("Deal or no deal?")
    headline = st.container()
    figures = st.container()
    controls = st.container()
    settings = st.expander("Settings and assumptions")
    try:
        _, original = read_enquiry()
    except (OSError, ValueError):
        original = ""
    quote = re.search(r"\b(\d+) days from invoice\b", original, re.I)
    schedule = st.session_state.get("steamline_schedule_evidence")
    timing = st.session_state.get("steamline_payment_scenario")
    plan = st.session_state.get("steamline_cash_out")
    forecast = st.session_state.get("steamline_cash_forecast") or {}
    current_schedule = {key: schedule[key] for key in ("original", "demo_dates", "record_dates")} if schedule else None
    if plan and plan["schedule"] != current_schedule:
        st.warning("The Offer schedule changed since Pricing last ran. Reopen Pricing to use your edited supplier plan.")
        plan = None
    ref = st.query_params.get("decision_review")
    if ref:
        try:
            prior = load_review(ref)
            if not prior or prior["inputs"].get("workflow") != "decision":
                raise ValueError("Unknown decision review")
            if not plan:
                plan = prior["inputs"]["plan"]
        except (OSError, ValueError, KeyError):
            st.error("This decision review could not be restored. Remove the review reference and rebuild the scenario.")
            return
    else:
        prior = None
    defaults = prior["inputs"] if prior else {}
    demo = settings.radio("Decision inputs", ["Larkhall records and estimates", DEMO],
                    index=int(defaults.get("demo", False)), horizontal=True, key="decision_input_mode") == DEMO
    if defaults and defaults["demo"] != demo:
        defaults = {}
    cadence = schedule["original"] if schedule else delivery_frequency(original)
    plan = None if demo else plan
    basis = None if demo else forecast.get("decision_basis") or defaults.get("basis")
    basis_source = forecast.get("opening_source") if forecast.get("decision_basis") else defaults.get("opening_source")
    if basis:
        settings.caption("Opening cash and planned business-as-usual payments come from Cash.")
    if demo:
        settings.info("Illustrative only: £12,000 opening, £3,000 buffer, £4,000 first batch on 5 January, "
                "£3,000 payroll on 25 January and £4,000 second batch on 5 February. Receipt values are illustrative.")
    elif plan:
        settings.caption("Price supplies the proposed invoice value, costs and estimated supplier dates.")
    else:
        settings.caption("Starting estimates use 28 kg at £19.50/kg (LCR-1265.pdf), not a Steamline quote. "
                         "Edit the numbers in Price.")
    original_days = st.session_state.get("steamline_confirmed_payment_days", int(quote[1]) if quote else 60)
    if quote:
        settings.caption(f"Payment clock: “{quote[0]}” · {ENQUIRY.name}. The enquiry does not say when to issue invoices.")
    else:
        st.warning("Payment clock unclear. This estimate starts from the invoice date you assume.")
    controls_context = (demo, timing["days"] if timing else None)
    if st.session_state.get("decision_controls_context") != controls_context:
        st.session_state["decision_controls_context"] = controls_context
        st.session_state[TERMS_KEY] = defaults.get("days", timing["days"] if timing and not demo else original_days)
        st.session_state[DEPOSIT_KEY] = defaults.get("deposit_pct", 0)
        st.session_state.pop(COMPARISON_KEY, None)
        st.session_state.pop(SPEND_CHANGE_KEY, None)
    controls.header("Explore the deal")
    controls.caption(f"Original offer: {original_days} days from invoice · repeat deliveries · no deposit stated.")
    term_buttons = controls.columns(2)
    for col, days in zip(term_buttons, (60, 90)):
        col.button(f"{days} days", on_click=st.session_state.__setitem__, args=(TERMS_KEY, days), width="stretch")
    a, b, c = controls.columns(3)
    terms = a.number_input("Payment days from invoice", min_value=0, max_value=max(365, original_days),
                           key=TERMS_KEY)
    choice = b.radio("Deliveries", [TRIAL, REPEAT], index=1, key=FREQUENCY_KEY)
    deposit_pct = c.number_input("Deposit (%)", min_value=0, max_value=100, step=5, key=DEPOSIT_KEY)
    if terms != original_days or deposit_pct or choice == TRIAL:
        controls.caption("Your proposal is not agreed. The original enquiry is unchanged.")
    b, c = settings.columns(2)
    buffer_default = 3000 if demo else forecast["buffer"] if forecast.get("decision_basis") else 4000
    buffer = money(b.number_input("Maya’s cash buffer (£)", min_value=0.0, value=float(defaults.get("buffer", buffer_default))))
    schedule_dates = (schedule["record_dates"] or schedule["demo_dates"]) if schedule else None
    plan_dates = tuple(date.fromisoformat(day) if isinstance(day, str) else day for day in plan["dates"]) if plan else ()
    default_dates = (date(2027, 1, 5), date(2027, 2, 5)) if demo else (
        plan_dates or schedule_dates or (date(2027, 1, 11), date(2027, 1, 11) + timedelta(days=(cadence or {}).get("interval") or 7))
    )
    first = c.date_input("Assumed first invoice date", value=date.fromisoformat(defaults["invoice"]) if defaults.get("invoice") else default_dates[0])
    if len(default_dates) == 1:
        settings.caption("The saved plan contains one delivery. For the comparison, another identical batch is modelled "
                   "using the stated cadence or an assumed seven-day gap.")
    dates = default_dates if len(default_dates) > 1 else (
        default_dates[0], default_dates[0] + timedelta(days=(cadence or {}).get("interval") or 7),
    )
    invoices = tuple(first + (day - dates[0]) for day in dates)
    try:
        opening, start, opening_source, baseline, rows, invoice_value = forecast_inputs(demo, plan, dates, basis, basis_source)
    except (OSError, ValueError) as error:
        st.error(str(error))
        return
    if first < start:
        st.error(f"Enter an invoice date on or after forecast start: {day_label(start)}.")
        return
    if plan and len(plan_dates) == 1:
        rows += [{**row, "delivery": 2, "date": row["date"] + (dates[1] - dates[0]) if row["date"] else None,
                  "status": "Assumed repeat of the first batch’s timing"}
                 for row in rows if row["delivery"] == 1]
    dated, omitted = pricing_payment_events(rows, start)
    source = "illustrative amount" if demo else "Pricing’s proposed invoice value" if plan else "LCR-1265.pdf comparison"
    events = order_events(invoices, terms, invoice_value, deposit_pct, dated, start, source)
    original_events = order_events(invoices, original_days, invoice_value, 0, dated, start, source)
    horizon = date.fromisoformat(str(basis["end"])) if basis else date(2027, 3, 31)
    end = max(horizon, invoices[-1] + timedelta(days=max(90, terms, original_days)),
              *(event.date for event in baseline), *(event.date for _, event in dated))
    first_days, repeat_days, alert = repeat_funding_review(opening, start, end, buffer, baseline, events, dated)
    _, original_path, _ = repeat_funding_review(opening, start, end, buffer, baseline, original_events, dated)
    scale_paths = [original_path, first_days, repeat_days]
    for comparison_terms in {60, 90} - {terms}:
        comparison = order_events(invoices, comparison_terms, invoice_value, deposit_pct, dated, start, source)
        scale_paths.extend(repeat_funding_review(opening, start, end, buffer, baseline, comparison, dated)[:2])
    single, repeated = forecast_summary(first_days, buffer), forecast_summary(repeat_days, buffer)
    active_rows = rows if choice == REPEAT else [row for row in rows if row["delivery"] in (None, 1)]
    selected_payments, active_omitted = (dated, omitted) if choice == REPEAT else pricing_payment_events(active_rows, start)
    first_receipt = events[1].date
    before = pre_receipt_payments(selected_payments, first_receipt)
    upfront = supplier_spend(before)
    active_alert = alert if choice == REPEAT else None
    motion_from, prior_bars = track_deal_change(st.session_state, terms, first_receipt, choice, category_spend(before))
    current = repeated if choice == REPEAT else single
    if current["lowest"] < buffer:
        headline.subheader(f"Cash falls {pounds(buffer - current['lowest'])} below your buffer.")
    elif active_omitted:
        headline.subheader("Cash stays above your buffer in the model, but some costs are missing.")
    else:
        headline.subheader("Cash meets your buffer in this scenario.")
    if demo:
        headline.caption("Illustrative demo · not a live quote or forecast")
    if active_alert:
        headline.caption("Fiona’s review is required before a recommendation.")
    spend, paid, risk = figures.columns(3)
    spend.metric("Upfront supplier spend", pounds(upfront))
    spend.caption("Known and estimated deal payments only; excludes ordinary payroll and bills.")
    paid.metric("First invoice balance · estimate", pounds(events[1].amount))
    paid.caption(f"{day_label(first_receipt)} · {terms} days from {day_label(first)} assumed invoice")
    if deposit_pct:
        paid.caption(f"{pounds(events[0].amount)} deposit per delivery · {pounds(invoice_value)} total per invoice.")
        st.caption("Deposits offset cash required but do not change supplier spend. If a deposit and supplier cost "
                   "share a day, verify the deposit clears before spending; the chart uses daily closes.")
    risk.metric(f"Lowest projected cash · {choice}", pounds(current["lowest"]))
    risk.caption(f"Cash buffer: {pounds(buffer)}")
    spending_change = st.session_state.get(SPEND_CHANGE_KEY)
    if spending_change:
        then, now = spending_change
        effect = " larkhall-flash" if prior_bars else ""
        st.html(f'<div role="status" class="larkhall-update{effect}">Last delivery change · '
                f'Upfront spend: <strong>{pounds(then)} → {pounds(now)}</strong></div>')
    movement = (first_receipt - original_events[1].date).days
    if movement:
        st.markdown(f"**Steamline pays {abs(movement)} days {'later' if movement > 0 else 'earlier'}.**")
    payment_timeline(original_events[1], events[1], start, end, motion_from)
    if active_omitted:
        st.warning("Upfront total is incomplete. Unknown or out-of-range supplier payments are not plotted.")
        with st.expander("Missing costs and dates"):
            for item in active_omitted:
                st.write(item)
    st.header("Cash-flow forecast")
    st.caption("Hover or tap a marker for the date, amount and source. Markers follow your scenario.")
    active_days = repeat_days if choice == REPEAT else first_days
    active_orders = events if choice == REPEAT else events[:2]
    markers = [("Supplier payment", event) for _, event in selected_payments]
    markers += [("Payroll", event) for event in baseline
                if any(word in event.description.lower() for word in ("payroll", "wages", "salary"))]
    markers += [("First invoice balance", events[1])]
    markers += [("Deposit", event) for event in active_orders[::2] if event.amount]
    cash_chart(original_path, active_days, scale_paths, buffer, markers)
    repeat_before = pre_receipt_payments(dated, first_receipt)
    upfront_chart(before, prior_bars, max(category_spend(repeat_before).values()))
    voice_context = sha256(repr((choice, opening, buffer, before, active_rows, invoices, baseline, events[:2])).encode()).hexdigest()
    with st.expander("Ask about this deal · Voice or text"):
        show_deal_questions(choice=choice, delivery_count=len(invoices), before=before, rows=active_rows,
                            first_receipt=first_receipt, omitted=active_omitted, deposit_pct=deposit_pct,
                            review_required=bool(active_alert), context=voice_context)
    details = st.expander("Cash timeline and comparison details")
    details.header("Cash timeline")
    timeline = [row for _, row in selected_payments] + [event for event in active_orders if event.amount or event in events[1::2]]
    timeline += [event for event in baseline if event.date <= first_receipt]
    details.dataframe([{"Date": day_label(row.date), "Cash movement": row.description,
                   "Cash (£)": pounds(row.amount), "Source / status": row.source}
                  for row in sorted(timeline, key=lambda row: row.date)], hide_index=True)
    if before:
        for index, row in before:
            if index and index > 1:
                details.write(f"**Repeat funding · {day_label(row.date)}:** {row.description}, {pounds(-row.amount)} before first receipt.")
    if any(row.date == first_receipt for _, row in selected_payments):
        details.caption("Supplier payments on the first receipt date are not counted as earlier payments; confirm the order of cash movements.")
    details.header("What changes the decision?")
    details.caption(f"Only delivery frequency changes between scenarios. Buffer {pounds(buffer)}; "
               f"opening cash {pounds(opening)} · {opening_source}. Assumed invoices follow the delivery spacing.")
    for name, summary in ((TRIAL, single), (REPEAT, repeated)):
        details.write(f"**{name}:** lowest {pounds(summary['lowest'])} on {day_label(summary['date'])}; "
                 f"{summary['days_below']} days below the buffer.")
    sentence, verdict = decision_summary(single, repeated, buffer, choice, alert, demo=demo)
    details.write(sentence)
    details.caption(verdict)
    show_sources(original, cadence, timing)
    with st.expander("Download payment, pricing and opening evidence"):
        supporting_downloads([opening_source, *(row.source for row in timeline),
                              "LCR-1265.pdf" if not demo else ""], prefix="decision_evidence")
    if active_alert:
        review_inputs = dict(workflow="decision", demo=demo, plan=plan, days=terms, deposit_pct=deposit_pct, buffer=str(buffer),
                             invoice=first.isoformat(), invoices=invoices, events=events, dated=dated,
                             baseline=baseline, opening=str(opening), basis=basis, opening_source=opening_source)
        try:
            with st.expander("Fiona’s review"):
                approved = decision_review(active_alert, review_inputs, opening_source, buffer, terms, active_omitted)
        except (OSError, ValueError):
            st.error("Could not save or read Fiona’s review. No recommendation will be displayed.")
            return
        if approved:
            st.success(f"Decision: {approved}. {sentence}")
    else:
        if alert and choice == TRIAL:
            st.caption("Repeat deliveries would still require Fiona’s review. This is a separate one-trial scenario.")
        if ref:
            del st.query_params["decision_review"]
        if current["lowest"] < buffer:
            st.warning(f"Decision: Ask for different terms or turn down this schedule. "
                       f"The projected low is {pounds(buffer - current['lowest'])} below your buffer.")
        elif active_omitted:
            st.info("Decision: Wait for missing supplier details before accepting. "
                    f"The modelled low is {pounds(current['lowest'])}, but some costs are not included.")
        else:
            st.success(f"Decision: This schedule passes the modelled cash-buffer test. "
                       f"The projected low is {pounds(current['lowest'])}; confirm the assumptions before committing.")


if __name__ == "__main__":
    main()
