from datetime import date
from decimal import Decimal
from pathlib import Path
from runpy import run_path
from unittest import TestCase

from streamlit.testing.v1 import AppTest


PAGE = Path(__file__).resolve().parents[1] / "pages" / "2_Pricing.py"
price_delivery = run_path(str(PAGE))["price_delivery"]


class PricingTest(TestCase):
    def test_cash_out_uses_assumed_supplier_terms_and_flags_missing_dates(self):
        app = AppTest.from_file(str(PAGE)).run()
        plan = app.session_state["steamline_cash_out"]
        beans = [row for row in plan["rows"] if row["description"] == "Green beans"]
        self.assertEqual([row["date"] for row in beans], [date(2027, 2, 10), date(2027, 2, 17)])
        self.assertEqual([row["amount"] for row in beans], [Decimal("280.00")] * 2)
        self.assertIn("Due Date 09/12/2026", beans[0]["source"])
        self.assertIn("Assumed", beans[0]["status"])
        carton = next(row for row in plan["rows"] if row["description"] == "Shipping cartons")
        self.assertEqual(carton["amount"], Decimal("3.02"))
        app.number_input(key="courier_False").set_value(15).run()
        next(widget for widget in app.number_input if widget.label.startswith("One-off")).set_value(50).run()
        plan = app.session_state["steamline_cash_out"]
        missing = [row for row in plan["rows"] if row["date"] is None]
        self.assertEqual([(row["delivery"], row["amount"]) for row in missing],
                         [(1, Decimal("18.00")), (2, Decimal("18.00")), (None, Decimal("50.00"))])
        self.assertTrue(any("Fiona: confirm missing" in item.value for item in app.warning))

    def test_illustrative_20kg_delivery(self):
        result = price_delivery(20, 15, 80, 6, 0.50, 0, 10, 20)
        self.assertEqual(result.green_kg, 25)
        self.assertEqual(result.packaging, 10)
        self.assertEqual(result.revenue, 300)
        self.assertEqual(result.cost, 180)
        self.assertEqual(result.left, 120)
        self.assertEqual(result.margin, 40)
        self.assertEqual(result.break_even, Decimal("9.00"))

    def test_real_records_leave_unquoted_delivery_out(self):
        app = AppTest.from_file(str(PAGE)).run()
        self.assertFalse(app.exception)
        self.assertIn("Delivery charge is unknown", app.warning[0].value)
        self.assertEqual([item.value for item in app.metric], ["£546.00", "£288.51", "£257.49", "47.2%", "£10.31"])

    def test_standalone_payment_term_does_not_change_delivery_economics(self):
        app = AppTest.from_file(str(PAGE)).run()
        before = [item.value for item in app.metric]
        days = next(widget for widget in app.number_input if widget.label.startswith("Revised scenario"))
        days.set_value(90).run()
        self.assertEqual([item.value for item in app.metric], before)
        self.assertTrue(any(
            item.value == "You earn the same amount per delivery, but you wait another 30 days for the cash."
            for item in app.markdown
        ))

    def test_multipage_scenario_keeps_existing_pricing_inputs(self):
        app = AppTest.from_file(str(PAGE.parents[1] / "app.py")).run()
        app.switch_page("pages/2_Pricing.py").run()
        app.number_input(key="quantity_False").set_value(37.0)
        app.number_input(key="price_False").set_value(21.0)
        app.number_input(key="courier_False").set_value(15.0).run()
        before = [item.value for item in app.metric]
        self.assertEqual(before[0], "£777.00")

        app.switch_page("pages/1_Offer.py").run()
        next(button for button in app.button if button.label == "Load sample WhatsApp message").click().run()
        self.assertTrue(any("not part of the data pack" in item.value for item in app.info))
        next(button for button in app.button if button.label == "Apply to scenario").click().run()
        app.switch_page("pages/2_Pricing.py").run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["steamline_confirmed_payment_days"], 60)
        self.assertEqual(app.number_input(key="pricing_payment_days_90").value, 90)
        self.assertEqual([item.value for item in app.metric], before)
