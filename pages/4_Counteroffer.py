import re
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple

import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
ENQUIRY = Path("this-week/larkhall/email/2026-12-01_1830_fwd_steamline_supply.eml")
ORIGINAL = "Accept the original terms"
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
    return f"£{value:,.2f}"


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
    if option == ORIGINAL and full.shortfall:
        proposed = f"I'm considering a first delivery of {kg:g} kg, but I can't commit on these payment terms yet."
    else:
        proposed = f"I can offer a {kind} delivery of {kg:g} kg of Arch Rival."
    price_line = f"My proposed price is {money(price)} per kg ({money(deal.invoice)} for this delivery)."
    deposit_line = ""
    if option == DEPOSIT and deal.shortfall:
        deposit_line = (
            f"To go ahead, I'd need a {money(deal.shortfall)} deposit before I commit to any upfront costs. "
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


def main():
    st.set_page_config(page_title="Negotiate payment terms", page_icon="☕", layout="wide")
    st.title("Negotiate payment terms")
    st.write("Find a first delivery Maya can fund, then turn it into a proposal for Priya.")

    original_days, source = read_original_terms()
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
            quantity = st.number_input("First delivery (roasted kg)", min_value=0.01, value=100.0)
            price = st.number_input("Proposed selling price (£/kg)", min_value=0.0, value=100.0)
        with costs:
            variable = st.number_input("Variable upfront cost (£/kg)", min_value=0.0, value=50.0)
            fixed = st.number_input("Fixed cost per delivery (£)", min_value=0.0, value=1000.0)
            st.caption("Include costs paid before the customer pays. Fixed costs (e.g. courier) stay in full for a trial.")
        with payment:
            limit = st.number_input("Maximum of Maya’s own cash (£)", min_value=0.0, value=2000.0)
            days = st.number_input("Balance payment terms (days from invoice)", min_value=0, value=original_days, step=1)
        proposed_date = st.date_input("Proposed delivery date (optional)", value=None)
    st.caption("Use actual GBP cash costs including VAT where payable and the total customer invoice price; "
               "this compares first-delivery funding, not profit or the wider cash forecast.")

    full = delivery_cost(quantity, price, variable, fixed, limit)
    st.header("Compare first-delivery options")
    st.caption(f"Full delivery upfront: {quantity:g} kg × {money(variable)}/kg + {money(fixed)} fixed = {money(full.upfront)}. "
               f"Full invoice: {quantity:g} kg × {money(price)}/kg = {money(full.invoice)}.")
    original_col, deposit_col, trial_col = st.columns(3)
    with original_col.container(border=True):
        st.subheader(ORIGINAL)
        st.caption(f"{original_days} days from invoice. No deposit assumed." if original_days is not None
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
            st.write(f"**{money(full.balance_after_deposit)}** payable later.")
            st.success(f"Own cash needed: {money(full.upfront - full.shortfall)}.")
        else:
            st.error("The deposit needed exceeds the full invoice value. This option cannot cover the gap.")
    with trial_col.container(border=True):
        st.subheader(TRIAL)
        trial_quantity = st.number_input("Trial delivery (roasted kg)", min_value=0.01, value=20.0)
        trial = delivery_cost(trial_quantity, price, variable, fixed, limit)
        st.metric("Trial upfront cost", money(trial.upfront))
        st.caption(f"{trial_quantity:g} kg × {money(variable)}/kg + {money(fixed)} fixed. No deposit.")
        if trial_quantity >= quantity:
            st.error("Enter a trial quantity smaller than the first delivery.")
        elif trial.shortfall:
            st.error(f"{money(trial.shortfall)} over your cash limit.")
        else:
            st.success(f"Fits without a deposit. {money(trial.invoice)} payable later.")

    st.header("Draft a message to Priya")
    option = st.radio("Choose an option to draft", [ORIGINAL, DEPOSIT, TRIAL], index=1, horizontal=True)
    if option == DEPOSIT and not full.deposit_covers_gap:
        st.warning("No deposit counteroffer fits these inputs. Try a smaller delivery or revise the costs or price.")
        return
    if option == TRIAL and (trial_quantity >= quantity or trial.shortfall):
        st.warning("Reduce the trial quantity or revise the inputs before drafting this offer.")
        return
    if option != ORIGINAL and days != original_days:
        st.caption("The draft uses the edited payment terms, not the original enquiry’s terms.")
    draft_days = original_days if option == ORIGINAL else days
    suggested = reply(option, quantity, price, full, trial_quantity, trial, draft_days, proposed_date)
    draft_key = sha256(suggested.encode()).hexdigest()[:16]
    st.caption("Changing the selected terms or quantity regenerates the draft.")
    draft = st.text_area("Edit the message", value=suggested, height=245, key=f"draft_{draft_key}")
    st.caption("After editing, click outside the draft or press Ctrl+Enter to update the preview. "
               "Use the copy icon in the upper-right corner of the preview.")
    st.code(draft, language=None, wrap_lines=True)


if __name__ == "__main__":
    main()
