import json
import os
import re
from datetime import date
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import NamedTuple

import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
ENQUIRY = Path("this-week/larkhall/email/2026-12-01_1830_fwd_steamline_supply.eml")
ORIGINAL = "Accept the original terms"
REVISED = "Accept the revised terms"
DEPOSIT = "Ask for a deposit"
TRIAL = "Offer a smaller trial"
PENNY = Decimal("0.01")


class FirstDelivery(NamedTuple):
    invoice: Decimal
    upfront: Decimal
    shortfall: Decimal
    deposit_percent: Decimal | None
    deposit_covers_gap: bool
    balance_after_deposit: Decimal | None


def money(value):
    return f"-£{abs(value):,.2f}" if value < 0 else f"£{value:,.2f}"


def delivery_cost(quantity, price, variable_per_kg, fixed_cost, cash_limit):
    kg, price, variable, fixed, limit = (
        Decimal(str(value)) for value in (quantity, price, variable_per_kg, fixed_cost, cash_limit)
    )
    invoice = (kg * price).quantize(PENNY, rounding=ROUND_HALF_UP)
    upfront = (kg * variable + fixed).quantize(PENNY, rounding=ROUND_HALF_UP)
    shortfall = max(Decimal(0), upfront - limit.quantize(PENNY, rounding=ROUND_FLOOR))
    covers_gap = shortfall <= invoice
    return FirstDelivery(
        invoice, upfront, shortfall, shortfall / invoice * 100 if invoice else None,
        covers_gap, invoice - shortfall if covers_gap else None,
    )


def read_original_terms():
    try:
        message = BytesParser(policy=policy.default).parsebytes((ROOT / ENQUIRY).read_bytes())
    except FileNotFoundError:
        return None, ""
    _, separator, priya = message.get_content().partition("---------- Forwarded message ---------")
    if not separator:
        return None, ""
    terms = re.search(r"\b(\d+) days from invoice\b", priya)
    return (int(terms[1]) if terms else None), priya.strip()


def reply(option, quantity, price, full, trial_quantity, trial, days, delivery_date):
    trial_option = option == TRIAL
    deal = trial if trial_option else full
    kg = trial_quantity if trial_option else quantity
    kind = "trial" if trial_option else "first"
    balance = deal.invoice
    if option in (ORIGINAL, REVISED) and full.shortfall:
        proposed = f"I'm considering a first delivery of {kg:g} kg, but I can't commit on these payment terms yet."
    else:
        proposed = f"I can offer a {kind} delivery of {kg:g} kg of Arch Rival."
    price_line = f"My proposed price is {money(price)} per kg ({money(deal.invoice)} for this delivery)."
    deposit_line = ""
    if option == DEPOSIT and deal.shortfall:
        deposit_line = (
            f"To go ahead, I'd need a {money(deal.shortfall)} deposit before I commit to any upfront costs for fulfilment. "
            "What date could you pay it? "
        )
        balance = deal.balance_after_deposit
    if not balance:
        balance_line = "There would be no remaining balance." if deposit_line else "There would be no payment due."
    elif days is None:
        balance_line = f"How many days from invoice would the {money(balance)} balance be payable?"
    elif days == 0:
        balance_line = f"The {money(balance)} balance would be payable on the invoice date."
    else:
        balance_line = f"The {money(balance)} balance would be payable {days} days from invoice."

    if delivery_date is None:
        date_line = f"What date would work for the {kind} delivery to your Vauxhall kitchen?"
    else:
        date_line = f"Would {delivery_date.day} {delivery_date:%B %Y} work for delivery to your Vauxhall kitchen?"
    return f"Hi Priya,\n\n{proposed} {price_line}\n\n{deposit_line}{balance_line}\n\n{date_line}\n\nThanks,\nMaya"


def show_repeat_delivery_risk(days, forecast):
    timing = forecast["terms"].get(days) if forecast else None
    if forecast and forecast["delivery_count"] > 1 and timing:
        low_date = timing["date"]
        overlap = ("Delivery costs overlap before receipts arrive."
                   if timing["overlap"] else "No delivery costs overlap before receipts arrive in this forecast.")
        st.warning(
            f"Cash forecast at {days} days: {forecast['delivery_count']} deliveries, "
            f"lowest balance {money(timing['lowest'])} on {low_date.day} {low_date:%B %Y}, "
            f"{timing['days_below']} days below the {money(forecast['buffer'])} buffer. {overlap} "
            "This uses the deliveries and receipts entered in Forecast. Update those inputs to check a deposit or smaller trial."
        )
    else:
        st.info("If you plan repeat deliveries, check Forecast the cash gap at these terms before committing. "
                "This first-delivery deposit does not cover costs that overlap before earlier invoices are paid.")


def review_file(review_id):
    if not re.fullmatch(r"[a-f0-9]{64}", review_id or ""):
        raise ValueError("Invalid Fiona review reference.")
    root = Path(os.environ.get("LARKHALL_REVIEW_DIR", Path.home() / ".larkhall-cashflow" / "reviews"))
    return root / f"{review_id}.json"


def load_review(review_id):
    try:
        return json.loads(review_file(review_id).read_text())
    except FileNotFoundError:
        return None


def save_review(review_id, record):
    path = review_file(review_id)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        json.dump(record, tmp, default=str)
    Path(tmp.name).replace(path)


def serialisable_forecast(forecast):
    return json.loads(json.dumps(forecast, default=str))


def supporting_downloads(sources):
    text = " ".join(sources)
    for path in sorted((ROOT / "clients/larkhall").rglob("*")):
        if path.suffix in (".csv", ".pdf") and path.name in text and path.is_file():
            st.download_button(f"Download {path.name}", path.read_bytes(), file_name=path.name, key=f"review_{path.name}")


def fiona_review(review_id, record, options, evidence_matches):
    forecast, inputs = record["forecast"], record["inputs"]
    terms = str(inputs["days"])
    alert = forecast["review"].get(terms)
    st.header("Needs Fiona’s review")
    if not alert:
        st.warning("The selected terms have not been forecast. Re-run Forecast at these terms before Fiona can approve.")
    else:
        st.write(f"On {date.fromisoformat(alert['date']):%d %B %Y}, the model projects "
                 f"**{money(Decimal(alert['balance']))}** with repeat deliveries, versus "
                 f"**{money(Decimal(alert['first_balance']))}** with one delivery. Against the "
                 f"**{money(Decimal(forecast['buffer']))}** buffer, the repeat shortfall is "
                 f"**{money(Decimal(alert['shortfall']))}**; repeat costs worsen it by "
                 f"**{money(Decimal(alert['worsening']))}**.")
        st.caption(f"First receipt projected on {date.fromisoformat(alert['first_receipt']):%d %B %Y}. "
                   f"Opening cash evidence: {forecast['opening_source']}.")
        st.dataframe([{"Date": day, "Payment": name, "GBP": money(Decimal(amount)), "Source / status": source}
                      for day, name, amount, source in alert["payments"]], hide_index=True)
        supporting_downloads([forecast["opening_source"], *(row[3] for row in alert["payments"])])
    st.markdown("**Assumptions and facts to verify**")
    for assumption in forecast["assumptions"]:
        st.write(f"• {assumption}")
    if record["status"] == "approved" and evidence_matches:
        st.success(f"Fiona approved: {record['option']}.")
        st.write(record["note"])
        return record["option"]
    if record["status"] == "clarification":
        st.info(f"Pending Fiona’s review. Clarification requested: {record['note']}")
    else:
        st.info("Pending Fiona’s review. This scenario has no recommendation or draft yet.")
    if not st.checkbox("Open Fiona’s review screen", key=f"reviewer_{review_id}"):
        return None
    st.caption("Demo reviewer mode on this installation; it does not authenticate Fiona or send notifications.")
    with st.form(f"fiona_review_{review_id}"):
        note = st.text_area("Fiona’s decision or question", value=record.get("note", ""))
        option = st.selectbox("Recommendation to approve", options) if options and evidence_matches else None
        request = st.form_submit_button("Request clarification")
        approve = st.form_submit_button("Record decision and approve recommendation", disabled=option is None)
        if request or approve:
            if not note.strip():
                st.error("Enter a question or the reason for your decision.")
            else:
                record.update(status="approved" if approve else "clarification",
                              note=note.strip(), option=option if approve else None)
                save_review(review_id, record)
                st.rerun()
    return None


def main():
    st.set_page_config(page_title="Negotiate payment terms", page_icon="☕", layout="wide")
    st.title("Negotiate payment terms")
    st.write("Find a first delivery Maya can fund, then turn it into a proposal for Priya.")

    live_forecast = st.session_state.get("steamline_cash_forecast")
    review_ref = st.query_params.get("fiona_review")
    try:
        saved = load_review(review_ref) if review_ref and live_forecast is None else None
    except (OSError, ValueError):
        st.error("Could not open Fiona’s review. Reopen the scenario from Forecast before generating a draft.")
        return
    if review_ref and live_forecast is None and saved is None:
        st.error("This review was not found. Reopen the scenario from Forecast before generating a draft.")
        return
    defaults = saved["inputs"] if saved else {}
    original_days, source = read_original_terms()
    original_days = st.session_state.get("steamline_confirmed_payment_days", original_days)
    scenario = st.session_state.get("steamline_payment_scenario")
    selected_days = defaults.get("days", scenario["days"] if scenario else original_days)
    if original_days is not None:
        st.caption(f"Priya requested {original_days} days from invoice. The comparison covers the first delivery only.")
    else:
        st.warning("Couldn't read payment terms from the forwarded enquiry. Confirm them with Priya or enter them below.")
    with st.expander("View source · Priya’s enquiry"):
        st.caption(ENQUIRY.as_posix())
        if source:
            st.text(source)
        else:
            st.write("The original message is unavailable.")

    st.info("Illustrative test case: 100 kg at £100/kg, £50/kg variable upfront costs, £1,000 fixed and a £2,000 cash limit. "
            "The quantities, price, costs and cash limit are editable assumptions, not a confirmed deal.")
    with st.container(border=True):
        order, costs, payment = st.columns(3)
        with order:
            quantity = st.number_input("First delivery (roasted kg)", min_value=0.01, value=defaults.get("quantity", 100.0))
            price = st.number_input("Proposed selling price (£/kg)", min_value=0.0, value=defaults.get("price", 100.0))
            trial_quantity = st.number_input("Trial delivery (roasted kg)", min_value=0.01,
                                             value=defaults.get("trial_quantity", 20.0))
        with costs:
            variable = st.number_input("Variable upfront cost (£/kg)", min_value=0.0, value=defaults.get("variable", 50.0))
            fixed = st.number_input("Fixed cost per delivery (£)", min_value=0.0, value=defaults.get("fixed", 1000.0))
            st.caption("Include costs paid before the customer pays. Fixed costs (e.g. courier) stay in full for a trial.")
        with payment:
            limit = st.number_input("Maximum of Maya’s own cash (£)", min_value=0.0, value=defaults.get("limit", 2000.0))
            days = st.number_input("Balance payment terms (days from invoice)", min_value=0, value=selected_days,
                                   step=1, key=f"counteroffer_payment_days_{selected_days}")
            if scenario and days == selected_days:
                label = " · Illustrative demo" if scenario["sample"] else ""
                st.caption(f"Applied from Offer · Reported by Maya · Proposed by Steamline · Not agreed{label}")
            elif days != original_days:
                st.caption("Manual scenario · Not agreed")
        proposed_date = st.date_input("Proposed delivery date (optional)",
                                      value=date.fromisoformat(defaults["proposed_date"]) if defaults.get("proposed_date") else None)
    st.caption("Use actual GBP cash costs including VAT where payable and the total customer invoice price; "
               "this compares first-delivery funding, not profit or the wider cash forecast.")

    full = delivery_cost(quantity, price, variable, fixed, limit)
    trial = delivery_cost(trial_quantity, price, variable, fixed, limit)
    accept_option = REVISED if days != original_days or scenario else ORIGINAL
    approved = None
    forecast = serialisable_forecast(live_forecast) if live_forecast else (saved["forecast"] if saved else None)
    if forecast and (str(days) in forecast["review"] or
                     (forecast["review"] and str(days) not in forecast["terms"])):
        inputs = dict(quantity=quantity, price=price, trial_quantity=trial_quantity, variable=variable,
                      fixed=fixed, limit=limit, days=days, proposed_date=proposed_date.isoformat() if proposed_date else None)
        review_id = sha256(json.dumps([forecast["scenario_id"], inputs], sort_keys=True).encode()).hexdigest()
        eligible = ([accept_option] if not full.shortfall else [])
        if full.deposit_covers_gap:
            eligible.append(DEPOSIT)
        if trial_quantity < quantity and not trial.shortfall:
            eligible.append(TRIAL)
        try:
            record = load_review(review_id)
            if not record:
                record = dict(status="pending", forecast=forecast, inputs=inputs)
                save_review(review_id, record)
            if review_ref != review_id:
                st.query_params["fiona_review"] = review_id
            approved = fiona_review(review_id, record, eligible, str(days) in forecast["review"])
        except (OSError, ValueError):
            st.error("Could not save or read Fiona’s review. No draft will be generated.")
            return
        if approved is None:
            show_repeat_delivery_risk(days, live_forecast)
            return
    elif review_ref:
        del st.query_params["fiona_review"]
    st.header("Compare first-delivery options")
    st.caption("The same upfront costs and cash limit mean the same minimum deposit for one delivery. "
               "Longer terms tie up the remaining cash for longer.")
    st.caption(f"Full delivery upfront: {quantity:g} kg × {money(variable)}/kg + {money(fixed)} fixed = {money(full.upfront)}. "
               f"Full invoice: {quantity:g} kg × {money(price)}/kg = {money(full.invoice)}.")
    timing = (f"{days} days from invoice" if days else "on the invoice date") if days is not None else None
    accept_col, deposit_col, trial_col = st.columns(3)
    with accept_col.container(border=True):
        st.subheader(accept_option)
        st.caption(f"Payment {timing}. No deposit assumed." if timing is not None
                   else "No deposit assumed; payment terms need confirmation.")
        st.metric("Own cash needed upfront", money(full.upfront))
        if full.shortfall:
            st.error(f"{money(full.shortfall)} over your cash limit.")
        else:
            st.success("Fits your cash limit.")
    with deposit_col.container(border=True):
        st.subheader(DEPOSIT)
        st.caption("Only works if Steamline pays before you start spending.")
        st.metric("Minimum deposit required", money(full.shortfall))
        st.write(f"{full.deposit_percent:,.2f}% of the invoice." if full.deposit_percent is not None
                 else "Deposit percentage unavailable: invoice value is zero.")
        if full.deposit_covers_gap:
            if full.balance_after_deposit and timing:
                st.write(f"**{money(full.balance_after_deposit)}** payable {timing}.")
            elif full.balance_after_deposit:
                st.write(f"**{money(full.balance_after_deposit)}** remaining; payment timing needs confirmation.")
            else:
                st.write("No remaining balance.")
            st.success(f"Own cash needed: {money(full.upfront - full.shortfall)}.")
        else:
            st.error("The deposit needed exceeds the full invoice value. This option cannot cover the gap.")
    with trial_col.container(border=True):
        st.subheader(TRIAL)
        st.metric("Trial upfront cost", money(trial.upfront))
        st.caption(f"{trial_quantity:g} kg × {money(variable)}/kg + {money(fixed)} fixed. No deposit.")
        if trial_quantity >= quantity:
            st.error("Enter a trial quantity smaller than the first delivery.")
        elif trial.shortfall:
            st.error(f"{money(trial.shortfall)} over your cash limit.")
        else:
            st.success(f"Fits without a deposit. {money(trial.invoice)} "
                       f"{f'payable {timing}.' if timing else 'remaining; payment timing needs confirmation.'}")

    show_repeat_delivery_risk(days, live_forecast)
    st.header("Draft a message to Priya")
    option = approved or st.radio("Choose an option to draft", [accept_option, DEPOSIT, TRIAL], index=1, horizontal=True)
    if option == DEPOSIT and not full.deposit_covers_gap:
        st.warning("No deposit counteroffer fits these inputs. Try a smaller delivery or revise the costs or price.")
        return
    if option == TRIAL and (trial_quantity >= quantity or trial.shortfall):
        st.warning("Reduce the trial quantity or revise the inputs before drafting this offer.")
        return
    suggested = reply(option, quantity, price, full, trial_quantity, trial, days, proposed_date)
    draft_key = sha256(suggested.encode()).hexdigest()[:16]
    st.caption("Changing the selected terms or quantity regenerates the draft. Nothing is sent; review and send it yourself.")
    draft = st.text_area("Edit the message", value=suggested, height=245, key=f"draft_{draft_key}")
    st.caption("After editing, click outside the draft or press Ctrl+Enter to update the preview. "
               "Use the copy icon in the upper-right corner of the preview.")
    st.code(draft, language=None, wrap_lines=True)


if __name__ == "__main__":
    main()
