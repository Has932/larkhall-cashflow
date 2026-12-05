from datetime import date
from pathlib import Path
from unittest import TestCase

from streamlit.testing.v1 import AppTest


PAGE = Path(__file__).resolve().parents[1] / "pages" / "1_Offer.py"


class OfferPageTest(TestCase):
    def test_repeat_delivery_and_payment_clock_evidence(self):
        app = AppTest.from_file(str(PAGE)).run()
        evidence = app.session_state["steamline_schedule_evidence"]
        self.assertEqual(evidence["original"]["quote"], "delivered weekly")
        self.assertEqual(evidence["original"]["interval"], 7)
        self.assertIsNone(evidence["record_dates"])
        self.assertEqual(evidence["question"],
                         "Would Larkhall need to fund a second delivery before Steamline pays for the first?")
        app.text_area(key="steamline_follow_up_text").set_value(
            "Maya: Steamline wants fortnightly deliveries. Priya asked for 90 days from delivery."
        ).run()
        evidence = app.session_state["steamline_schedule_evidence"]
        self.assertEqual(evidence["follow_up"]["quote"], "fortnightly deliveries")
        self.assertEqual(evidence["terms"][0]["quote"], "60 days from invoice")
        self.assertEqual(evidence["terms"][1]["clock"], "from delivery")
        self.assertFalse(any(button.label == "Apply to scenario" for button in app.button))
        app.checkbox[0].check().run()
        self.assertEqual(app.session_state["steamline_schedule_evidence"]["demo_dates"],
                         (date(2027, 1, 11), date(2027, 1, 18)))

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
        draft = next(widget for widget in app.text_area if widget.label == "Edit your reply")
        self.assertIn("Should the first delivery be on 11 January", draft.value)
        self.assertIn("invoice after each weekly delivery", draft.value)
        self.assertNotIn("invoice date or the delivery date", draft.value)
        draft.set_value("Hi Priya, which day should we deliver?").run()
        self.assertEqual(app.code[0].value, draft.value)

    def test_pasted_follow_up_requires_explicit_scenario_application(self):
        app = AppTest.from_file(str(PAGE)).run()
        transcript = app.text_area(key="steamline_follow_up_text")
        transcript.set_value("Maya: Steamline asked for 90 days from delivery.").run()
        self.assertFalse(any(button.label == "Apply to scenario" for button in app.button))
        app.text_area(key="steamline_follow_up_text").set_value(
            "Maya: Steamline proposed 90 days from invoice, then asked for 120 days from invoice."
        ).run()
        self.assertFalse(any(button.label == "Apply to scenario" for button in app.button))
        quote = "Maya: Steamline asked for 90 days from invoice."
        app.text_area(key="steamline_follow_up_text").set_value(f"{quote} Same quantity and price.").run()
        self.assertTrue(any(item.value == quote for item in app.text))
        self.assertTrue(any("60 days → 90 days" in item.value for item in app.markdown))
        self.assertNotIn("steamline_payment_scenario", app.session_state)
        next(button for button in app.button if button.label == "Apply to scenario").click().run()
        self.assertEqual(app.session_state["steamline_confirmed_payment_days"], 60)
        self.assertEqual(app.session_state["steamline_payment_scenario"],
                         {"days": 90, "quote": quote, "sample": False})
