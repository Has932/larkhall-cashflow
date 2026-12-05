from pathlib import Path
from unittest import TestCase

from streamlit.testing.v1 import AppTest


PAGE = Path(__file__).resolve().parents[1] / "pages" / "1_Offer.py"


class OfferPageTest(TestCase):
    def test_actual_enquiry_keeps_attribution_and_payment_start(self):
        app = AppTest.from_file(str(PAGE)).run()
        self.assertFalse(app.exception)
        sections = {section.label: section for section in app.expander}
        for term in ("Quantity", "Delivery frequency", "Price", "Payment terms"):
            self.assertIn(f"View source · {term}", sections)
        self.assertIn(
            "Our terms are 60 days from invoice",
            sections["View source · Payment terms"].markdown[0].value,
        )
        forwarded = sections["Read the full forwarded enquiry"]
        self.assertEqual(forwarded.text[0].value, "?!?!")
        self.assertIn("From: Priya Nair", forwarded.text[1].value)

    def test_benchmark_and_editable_draft(self):
        app = AppTest.from_file(str(PAGE)).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("84 kg + 84 kg = 168 kg" in item.value for item in app.markdown))
        draft = app.text_area[0]
        self.assertIn("Should the first delivery be on 11 January", draft.value)
        self.assertIn("invoice after each weekly delivery", draft.value)
        self.assertNotIn("invoice date or the delivery date", draft.value)
        draft.set_value("Hi Priya, which day should we deliver?").run()
        self.assertEqual(app.code[0].value, draft.value)
