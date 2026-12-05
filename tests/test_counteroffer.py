from pathlib import Path
from runpy import run_path
from unittest import TestCase

from streamlit.testing.v1 import AppTest


PAGE = Path(__file__).resolve().parents[1] / "pages" / "4_Counteroffer.py"
delivery_cost = run_path(str(PAGE))["delivery_cost"]


class CounterofferTest(TestCase):
    def test_illustrative_full_and_trial_delivery(self):
        full = delivery_cost(100, 100, 50, 1000, 2000)
        self.assertEqual(full.invoice, 10000)
        self.assertEqual(full.upfront, 6000)
        self.assertEqual(full.shortfall, 4000)
        self.assertEqual(full.deposit_percent, 40)
        self.assertEqual(full.balance_after_deposit, 6000)
        self.assertTrue(full.deposit_covers_gap)
        trial = delivery_cost(20, 100, 50, 1000, 2000)
        self.assertEqual(trial.upfront, 2000)
        self.assertEqual(trial.shortfall, 0)

    def test_deposit_cannot_exceed_the_invoice(self):
        full = delivery_cost(100, 39, 50, 1000, 2000)
        self.assertEqual(full.shortfall, 4000)
        self.assertGreater(full.shortfall, full.invoice)
        self.assertFalse(full.deposit_covers_gap)
        self.assertIsNone(full.balance_after_deposit)
        app = AppTest.from_file(str(PAGE)).run()
        next(widget for widget in app.number_input if widget.label.startswith("Proposed selling price")).set_value(39).run()
        self.assertTrue(any("exceeds the full invoice value" in item.value for item in app.error))
        self.assertFalse(app.text_area)

    def test_quantity_changes_comparison_and_draft(self):
        app = AppTest.from_file(str(PAGE)).run()
        self.assertFalse(app.exception)
        self.assertIn("60 days from invoice", app.expander[0].text[0].value)
        self.assertIn("£4,000.00 deposit before I commit", app.text_area[0].value)
        self.assertIn("£6,000.00 balance would be payable 60 days from invoice", app.text_area[0].value)
        next(widget for widget in app.number_input if widget.label.startswith("First delivery")).set_value(80).run()
        self.assertEqual([item.value for item in app.metric], ["£5,000.00", "£3,000.00", "£2,000.00"])
        self.assertIn("first delivery of 80 kg", app.text_area[0].value)
        self.assertIn("£3,000.00 deposit", app.text_area[0].value)

        app.radio[0].set_value("Offer a smaller trial").run()
        next(widget for widget in app.number_input if widget.label.startswith("Trial delivery")).set_value(10).run()
        self.assertEqual(app.metric[2].value, "£1,500.00")
        self.assertIn("trial delivery of 10 kg", app.text_area[0].value)
        self.assertIn("£1,000.00 balance", app.text_area[0].value)
        edited = "Hi Priya, could you confirm a delivery date for the trial?"
        app.text_area[0].set_value(edited).run()
        self.assertEqual(app.code[0].value, edited)
