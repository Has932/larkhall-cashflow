from pathlib import Path

from streamlit.testing.v1 import AppTest

from lib.offer import NEEDS_CONFIRMATION, customer_summary, extract_terms, find_enquiry, load_invoices, parse_enquiry

PAGE = str(Path(__file__).resolve().parent.parent / "pages" / "1_Offer.py")


def terms_by_name():
    enquiry = parse_enquiry(find_enquiry())
    return enquiry, {t.name: t for t in extract_terms(enquiry.original_body)}


def test_separates_maya_note_from_priya_wording():
    enquiry, _ = terms_by_name()
    assert enquiry.forwarder_note == "?!?!"
    assert enquiry.original_from.startswith("Priya Nair")
    assert "?!?!" not in enquiry.original_body
    assert enquiry.original_body.startswith("Hi Maya,")


def test_offer_terms():
    _, terms = terms_by_name()
    assert terms["Quantity"].stated == "about 1,400 kg per month of Arch Rival"
    assert "323 kg" in terms["Quantity"].estimate
    assert terms["Delivery frequency"].stated.startswith("Weekly")
    assert terms["Price"].status == NEEDS_CONFIRMATION
    assert terms["Payment terms"].stated == "60 calendar days from invoice"
    assert terms["Payment terms"].status == "Stated in enquiry"


def test_biggest_cafe_is_pilgrim():
    top = customer_summary(load_invoices()).iloc[0]
    assert top["customer"] == "Pilgrim Coffee House"
    assert top["largest_invoice_kg"] == 84


def test_page_renders_source_and_draft_question():
    at = AppTest.from_file(PAGE, default_timeout=30).run()
    assert not at.exception
    markdown = [m.value for m in at.markdown]
    assert any("60 days from invoice" in m and "orange-background" in m for m in markdown)
    draft = at.text_area[0].value
    assert "Would you like us to invoice each weekly delivery, or send one invoice a month?" in draft
    assert "Should our fixed price per kilo include delivery" in draft

    at.checkbox(key="q_Price_0").uncheck().run()
    assert "Should our fixed price per kilo include delivery" not in at.text_area[0].value


def test_edited_draft_survives_question_toggle():
    at = AppTest.from_file(PAGE, default_timeout=30).run()
    at.text_area(key="draft_text").set_value("Hi Priya, my own words.").run()
    at.checkbox(key="q_Price_0").uncheck().run()
    assert at.text_area(key="draft_text").value == "Hi Priya, my own words."
    rebuild = next(b for b in at.button if b.label == "Rebuild draft from ticked questions")
    rebuild.click().run()
    rebuilt = at.text_area(key="draft_text").value
    assert "Would you like us to invoice each weekly delivery" in rebuilt
    assert "Should our fixed price per kilo include delivery" not in rebuilt
