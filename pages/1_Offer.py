from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from pathlib import Path

import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
ENQUIRY = Path("this-week/larkhall/email/2026-12-01_1830_fwd_steamline_supply.eml")
INVOICES = Path("clients/larkhall/sales-invoices")
MONTHLY_KG = 1400
MENTIONED_MULTIPLE = 10


@dataclass(frozen=True)
class Term:
    name: str
    stated: str
    unresolved: str
    question: str
    source: str


def read_enquiry():
    forwarded = BytesParser(policy=policy.default).parsebytes((ROOT / ENQUIRY).read_bytes())
    maya_note, separator, original = forwarded.get_content().partition(
        "---------- Forwarded message ---------"
    )
    if not separator:
        raise ValueError("The original message could not be separated from Maya’s forward.")
    return maya_note.strip(), original.strip()


def offer_terms(original):
    paragraphs = original.split("\n\n")
    volume = next(part for part in paragraphs if "1,400 kg a month" in part)
    commercial = next(part for part in paragraphs if "60 days from invoice" in part)
    return (
        Term(
            "Quantity",
            f"About {MONTHLY_KG:,} kg of Arch Rival per month. Priya says this is "
            "“roughly ten times what your biggest cafe takes”.",
            "Whether the monthly volume is a commitment and how many kg go in each delivery.",
            "Is the 1,400 kg per month an estimate or a commitment, and how many kg "
            "should we plan for in each weekly delivery?",
            volume,
        ),
        Term(
            "Delivery frequency",
            "Weekly to Steamline’s central kitchen in Vauxhall. The roaster review "
            "is for all 11 cafés from 11 January.",
            "The first delivery date and the regular delivery day.",
            "Should the first delivery be on 11 January, and which day should we deliver each week?",
            volume,
        ),
        Term(
            "Price",
            "Priya asks Maya to quote her best price per kilo, fixed for the year, "
            "under a 12-month agreement. No price is quoted.",
            "The price in £ per kg. Maya is being asked to propose it.",
            "Is there a target price in £ per kg we should work to for the fixed annual quote?",
            commercial,
        ),
        Term(
            "Payment terms",
            "60 days from invoice.",
            "When invoices should be issued.",
            "Should we invoice after each weekly delivery or consolidate deliveries into a monthly invoice?",
            commercial,
        ),
    )


def show_invoice_comparison():
    st.header("How big is the order?")
    st.markdown("**Benchmark: Pilgrim Coffee House, November 2026**")
    st.caption("Historical invoices show coffee billed, not Steamline’s commitment.")
    invoices = (
        ("LCR-1261", "21 November 2026", (("Winter Star Christmas Blend", 57),
                                        ("Brazil Cerrado Single Origin", 27))),
        ("LCR-1275", "27 November 2026", (("Night Bus Dark Roast", 57),
                                        ("Colombia Huila Single Origin", 27))),
    )
    totals = []
    for number, date, coffee_lines in invoices:
        invoice_kg = sum(kg for _, kg in coffee_lines)
        totals.append(invoice_kg)
        with st.expander(f"View source · {number} — {date} — {invoice_kg} kg"):
            path = INVOICES / f"{number}.pdf"
            st.markdown(f"**Pilgrim Coffee House** · {date}")
            st.write("; ".join(f"{coffee}: {kg} kg" for coffee, kg in coffee_lines))
            st.caption(path.as_posix())
            st.download_button(
                "Download original invoice", (ROOT / path).read_bytes(),
                file_name=path.name, mime="application/pdf", key=number,
            )

    benchmark_kg = sum(totals)
    invoice_math = " + ".join(f"{kg} kg" for kg in totals)
    st.markdown(
        f"**November invoice total:** {invoice_math} = {benchmark_kg} kg. "
        f"**Estimated scale:** {MONTHLY_KG:,} kg ÷ {benchmark_kg} kg ≈ "
        f"**{MONTHLY_KG / benchmark_kg:.1f}×** the coffee on those two invoices."
    )
    st.caption(
        f"Taking Priya’s “roughly ten times” literally would imply a "
        f"{MONTHLY_KG:,} ÷ {MENTIONED_MULTIPLE} = {MONTHLY_KG // MENTIONED_MULTIPLE} kg/month "
        "benchmark. Priya doesn’t name the café or period. This comparison uses one month’s "
        "invoices across different blends; it doesn’t establish a weekly ordering pattern "
        "or an exact Steamline delivery quantity."
    )


def main():
    st.set_page_config(page_title="Understand the offer", page_icon="☕", layout="wide")
    st.title("Understand the offer")
    st.write("What is Steamline asking you to commit to, and what should you clarify before you reply?")
    try:
        maya_note, original = read_enquiry()
        terms = offer_terms(original)
    except FileNotFoundError:
        st.error(f"Upload the original forwarded Steamline enquiry at `{ENQUIRY.as_posix()}`.")
        return
    except (ValueError, StopIteration):
        st.error("This page expects the 1 December 2026 forwarded Steamline enquiry from the data pack.")
        return

    st.info("Priya asks for a price per kilo and a delivery plan by 11 December.")
    st.header("Offer summary")
    for term in terms:
        with st.container(border=True):
            name, stated, unresolved = st.columns([2, 5, 5])
            name.markdown(f"**{term.name}**")
            stated.markdown(f"**What Priya says**  \n{term.stated}")
            unresolved.markdown(f"**Needs confirmation**  \n{term.unresolved}")
            with st.expander(f"View source · {term.name}"):
                st.caption(f"Priya Nair · Original enquiry, 1 December 2026 · {ENQUIRY.as_posix()}")
                st.markdown(f"> {term.source.replace(chr(10), ' ')}")

    with st.expander("Read the full forwarded enquiry"):
        st.caption(ENQUIRY.as_posix())
        st.markdown("**Maya’s note when forwarding**")
        st.text(maya_note)
        st.markdown("**Priya’s original enquiry**")
        st.text(original)

    show_invoice_comparison()

    st.header("Draft a reply to Priya")
    questions = "\n".join(f"• {term.question}" for term in terms)
    draft = st.text_area(
        "Edit your reply",
        value=f"Hi Priya,\n\nThanks for getting in touch. A few quick questions before I put "
        f"the quote and delivery plan together:\n\n{questions}\n\nThanks,\nMaya",
        height=245,
    )
    st.caption("After editing, click outside the draft or press Ctrl+Enter to update the preview. "
               "Use the copy icon in the upper-right corner of the preview.")
    st.code(draft, language=None, wrap_lines=True)


if __name__ == "__main__":
    main()
