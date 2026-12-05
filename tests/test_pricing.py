from decimal import Decimal
from pathlib import Path
from runpy import run_path
from unittest import TestCase

from streamlit.testing.v1 import AppTest


PAGE = Path(__file__).resolve().parents[1] / "pages" / "2_Pricing.py"
price_delivery = run_path(str(PAGE))["price_delivery"]


class PricingTest(TestCase):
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
