"""Workflow 1 - Understand the offer.

"What exactly is Steamline asking me to commit to, and what do I need to clarify before I reply?"
Runs on its own: streamlit run pages/1_Offer.py
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.offer import (  # noqa: E402
    NEEDS_CONFIRMATION,
    REPO,
    THIS_WEEK,
    WEEKS_PER_MONTH,
    customer_summary,
    draft_reply,
    extract_terms,
    find_enquiry,
    highlight,
    load_cafes,
    load_invoices,
    monthly_kg,
    other_details,
    parse_enquiry,
)

st.set_page_config(page_title="Understand the offer", layout="wide")
st.title("1. Understand the offer")
st.caption("What exactly is Steamline asking me to commit to, and what do I need to clarify before I reply? "
           "Units: kg, £ and calendar days.")

# --- 1. Find the original enquiry -------------------------------------------------------------
enquiry_path = find_enquiry()
if enquiry_path is None:
    st.error(f"No Steamline enquiry found in `{THIS_WEEK.relative_to(REPO)}/`. Upload the forwarded email "
             "`this-week/larkhall/email/2026-12-01_1830_fwd_steamline_supply.eml` to continue.")
    st.stop()

enquiry = parse_enquiry(enquiry_path)
source_label = str(enquiry_path.relative_to(REPO))
priya_first_name = enquiry.original_from.split()[0] if enquiry.original_from else "Priya"

st.header("The enquiry")
st.caption(f"Source: `{source_label}`")
left, right = st.columns([1, 2])
with left:
    with st.container(border=True):
        st.markdown("**Added by Maya when forwarding** (not part of the offer)")
        st.markdown(f"From: {enquiry.forwarded_by}  \nTo: {enquiry.forwarded_to}  \nDate: {enquiry.forwarded_date}")
        st.markdown(f"> {enquiry.forwarder_note or '(no note)'}")
with right:
    with st.container(border=True):
        st.markdown(f"**{priya_first_name}'s original wording**")
        st.markdown(f"From: {enquiry.original_from}  \nDate: {enquiry.original_date}  \n"
                    f"Subject: {enquiry.original_subject}")
        st.text(enquiry.original_body)

# --- 2. Offer summary ------------------------------------------------------------------------
terms = extract_terms(enquiry.original_body)

st.header("Offer summary")
st.caption("Only the enquiry can confirm what Steamline wants. Estimates are labelled and are not commitments.")
widths = [1.2, 2.4, 1.3, 2.6, 1]
for col, label in zip(st.columns(widths), ["Term", "What the enquiry says", "Status", "Still to confirm", "Source"]):
    col.markdown(f"**{label}**")
for term in terms:
    c_term, c_says, c_status, c_confirm, c_source = st.columns(widths, vertical_alignment="top")
    c_term.markdown(f"**{term.name}**")
    c_says.markdown(term.stated)
    if term.estimate:
        c_says.caption(term.estimate)
    if term.status == NEEDS_CONFIRMATION:
        c_status.markdown(f":orange-badge[{NEEDS_CONFIRMATION}]")
    else:
        c_status.markdown(":green-badge[Stated in enquiry]")
    c_confirm.markdown(term.to_confirm)
    with c_source.popover("View source", use_container_width=True):
        st.markdown(f"**{term.name}** - {priya_first_name}'s wording")
        if term.excerpt:
            st.markdown(f"> {highlight(term.excerpt, term.match_text)}")
        else:
            st.markdown("The enquiry does not mention this.")
        st.caption(f"{enquiry.original_from}, {enquiry.original_date}  \n`{source_label}`")

details = other_details(enquiry.original_body)
if details:
    with st.expander("Other details in the enquiry"):
        st.dataframe(pd.DataFrame(details, columns=["Detail", "What the enquiry says", f"{priya_first_name}'s wording"]),
                     hide_index=True, use_container_width=True)

# --- 3. Order size in context ----------------------------------------------------------------
st.header("Order size in context")
invoices = load_invoices()
cafes = load_cafes()
summary = customer_summary(invoices)
quantity = next(t for t in terms if t.name == "Quantity")
proposed_monthly_kg = None
if quantity.match_text:
    proposed_monthly_kg = float(quantity.match_text.split("kg")[0].split()[-1].replace(",", ""))
    if "week" in quantity.match_text.lower():
        proposed_monthly_kg *= WEEKS_PER_MONTH

customer = st.selectbox("Compare with café", summary["customer"], index=0,
                        help="Defaults to the café with the highest average monthly kg on Larkhall's wholesale invoices.")
row = summary.set_index("customer").loc[customer]
cust_invoices = invoices[(invoices["customer"] == customer)].dropna(subset=["coffee_kg"]).sort_values("invoice_date")
largest = cust_invoices.loc[cust_invoices["coffee_kg"].idxmax()]
first, last = cust_invoices["invoice_date"].min(), cust_invoices["invoice_date"].max()
gaps = cust_invoices["invoice_date"].diff().dt.days.dropna()
cafe_row = cafes[cafes["cafe"] == customer]

m1, m2, m3, m4 = st.columns(4)
m1.metric("Steamline, per enquiry", f"{proposed_monthly_kg:,.0f} kg/month" if proposed_monthly_kg else NEEDS_CONFIRMATION)
m2.metric(f"{customer}, invoiced average", f"{row['avg_monthly_kg']:,.0f} kg/month")
m3.metric(f"Largest single {customer} invoice", f"{largest['coffee_kg']:,.0f} kg",
          help=f"{largest['invoice_no']} dated {largest['invoice_date']:%d %b %Y}")
if proposed_monthly_kg:
    m4.metric("Steamline vs this café", f"{proposed_monthly_kg / row['avg_monthly_kg']:.1f}x")

with st.container(border=True):
    st.markdown("**How the comparison is calculated**")
    lines = [
        f"1. **Enquiry (stated):** {priya_first_name} asks for *\"{quantity.match_text}\"* and says it is "
        f"*\"roughly ten times what your biggest cafe takes\"*. That implies the biggest café takes about "
        f"{proposed_monthly_kg:,.0f} ÷ 10 = **{proposed_monthly_kg / 10:,.0f} kg/month**." if proposed_monthly_kg else
        "1. **Enquiry:** no monthly quantity stated.",
        f"2. **Invoices (evidence):** {customer} has {int(row['invoices'])} wholesale invoices from "
        f"{first:%d %b %Y} to {last:%d %b %Y}, totalling {row['total_kg']:,.0f} kg of coffee. "
        f"Over {int(row['months_covered'])} months that is {row['total_kg']:,.0f} ÷ {int(row['months_covered'])} = "
        f"**{row['avg_monthly_kg']:,.0f} kg/month**.",
        f"3. **Order frequency (evidence):** {row['invoices_per_month']:.1f} invoices a month on average, "
        f"typically {gaps.median():.0f} days apart (median gap). A single invoice only shows what was bought "
        f"that day; the frequency is what turns it into a monthly or weekly rate.",
    ]
    if not cafe_row.empty:
        lines.append(f"4. **Maya's spreadsheet (her own estimate):** usual monthly volume for {customer} is "
                     f"**{cafe_row.iloc[0]['usual_monthly_kg']:,.0f} kg** - {cafe_row.iloc[0]['source']}.")
    if proposed_monthly_kg:
        weekly = proposed_monthly_kg / WEEKS_PER_MONTH
        cafe_weekly = row["avg_monthly_kg"] / WEEKS_PER_MONTH
        lines.append(f"5. **Estimate, needs confirmation:** weekly delivery ≈ {proposed_monthly_kg:,.0f} × 12 ÷ 52 = "
                     f"**{weekly:,.0f} kg**, versus about {cafe_weekly:,.0f} kg a week for {customer} "
                     f"(a {proposed_monthly_kg / row['avg_monthly_kg']:.1f}x multiple of the invoiced average).")
    st.markdown("\n".join(lines))

tab_month, tab_invoices, tab_all = st.tabs(["By month", "Invoices", "All cafés"])
with tab_month:
    st.dataframe(monthly_kg(invoices, customer).rename(columns={"month": "Month", "invoices": "Invoices",
                 "kg": "Coffee (kg)", "invoice_numbers": "Invoice numbers"}), hide_index=True, use_container_width=True)
with tab_invoices:
    table = cust_invoices[["invoice_no", "invoice_date", "customer", "coffee_kg", "coffee_lines", "source_file"]].copy()
    table["invoice_date"] = table["invoice_date"].dt.strftime("%d %b %Y")
    st.dataframe(table.rename(columns={"invoice_no": "Invoice", "invoice_date": "Date", "customer": "Customer",
                 "coffee_kg": "Coffee (kg)", "coffee_lines": "Coffee lines", "source_file": "Source"}),
                 hide_index=True, use_container_width=True)
    pick = st.selectbox("Open an invoice PDF", table["invoice_no"], index=int(table.reset_index().index[
        table["invoice_no"] == largest["invoice_no"]][0]))
    pdf_path = REPO / table.set_index("invoice_no").loc[pick, "source_file"]
    st.download_button(f"Download {pick}.pdf", pdf_path.read_bytes(), file_name=pdf_path.name, mime="application/pdf")
with tab_all:
    chart = summary[["customer", "avg_monthly_kg"]].rename(columns={"customer": "Customer", "avg_monthly_kg": "kg/month"})
    if proposed_monthly_kg:
        chart = pd.concat([pd.DataFrame([{"Customer": "Steamline (enquiry)", "kg/month": proposed_monthly_kg}]), chart])
    st.bar_chart(chart, x="Customer", y="kg/month", horizontal=True, sort="-kg/month")
    st.caption("Average monthly coffee kg per café from wholesale invoices (GBP, kg lines only). "
               "Halfmoon export invoices are priced per lot with no kg, so they are excluded.")

# --- 4. Help Maya reply ----------------------------------------------------------------------
st.header(f"Reply to {priya_first_name}")
st.caption("Only unresolved questions are included. Untick any you don't want to ask, then edit the draft.")
selected = []
for term in terms:
    for i, question in enumerate(term.questions):
        if st.checkbox(f"**{term.name}:** {question}", value=True, key=f"q_{term.name}_{i}"):
            selected.append(question)

draft = draft_reply(selected, recipient_first_name=priya_first_name)
if st.session_state.get("draft_text") in (None, st.session_state.get("draft_base")):
    st.session_state["draft_text"] = draft
st.session_state["draft_base"] = draft
if st.session_state["draft_text"] != draft:
    st.caption("You've edited the draft, so ticking or unticking questions won't overwrite it.")
    st.button("Rebuild draft from ticked questions",
              on_click=lambda: st.session_state.update(draft_text=draft))
edited = st.text_area("Draft message (editable)", height=320, key="draft_text")
st.markdown("**Copy-ready** (use the copy icon at the top right)")
st.code(edited or " ", language=None, wrap_lines=True)
st.download_button("Download draft (.txt)", edited, file_name="reply_to_priya.txt", mime="text/plain")
