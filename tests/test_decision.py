from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


PAGE = Path(__file__).resolve().parents[1] / "pages" / "5_Decision.py"
DEMO = "Illustrative £12,000 repeat-delivery example"


class DecisionTest(TestCase):
    def test_quick_terms_and_deposit_preserve_invoice_value(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", LARKHALL_REVIEW_DIR=directory):
            app = AppTest.from_file(str(PAGE)).run()
            app.radio(key="decision_input_mode").set_value(DEMO).run()
            self.assertTrue(any("6 March 2027 · 60 days" in item.value for item in app.caption))
            next(button for button in app.button if button.label == "90 days").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.number_input(key="decision_terms").value, 90)
            self.assertEqual([metric.value for metric in app.metric], ["£8,000.00", "£8,000.00", "£1,000.00"])
            self.assertTrue(any("5 April 2027 · 90 days" in item.value for item in app.caption))
            self.assertTrue(any("Steamline pays 30 days later." in item.value for item in app.markdown))
            receipt = next(item.proto.body for item in app.get("html") if "larkhall-receipt-track" in item.proto.body)
            self.assertIn("larkhall-slide", receipt)
            self.assertIn("6 March 2027", receipt)
            self.assertIn("5 April 2027", receipt)
            chart_spec = app.get("vega_lite_chart")[0].proto.spec
            self.assertIn("2027-04-05", chart_spec)
            self.assertIn("Original offer", chart_spec)
            self.assertIn('"Until": "2027-04-05"', chart_spec)
            review_ref = app.query_params["decision_review"]
            app.run()
            receipt = next(item.proto.body for item in app.get("html") if "larkhall-receipt-track" in item.proto.body)
            self.assertNotIn("larkhall-slide", receipt)
            self.assertTrue(any("Steamline pays 30 days later." in item.value for item in app.markdown))
            app.number_input(key="decision_deposit").set_value(10).run()
            self.assertEqual([metric.value for metric in app.metric], ["£8,000.00", "£7,200.00", "£2,600.00"])
            self.assertTrue(any("£800.00 deposit per delivery · £8,000.00 total per invoice." in item.value
                                for item in app.caption))
            self.assertNotEqual(app.query_params["decision_review"], review_ref)

    def test_frequency_updates_cash_timeline_lowest_and_decision(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", LARKHALL_REVIEW_DIR=directory):
            app = AppTest.from_file(str(PAGE)).run()
            self.assertFalse(app.exception)
            app.radio(key="decision_input_mode").set_value(DEMO).run()
            self.assertFalse(app.exception)
            repeat = "One delivery leaves £5,000 after payroll. A second delivery before Steamline pays would leave £1,000, which is £2,000 below your buffer."
            self.assertTrue(any(item.value == repeat for item in app.markdown))
            self.assertEqual([metric.value for metric in app.metric], ["£8,000.00", "£8,000.00", "£1,000.00"])
            self.assertEqual(app.dataframe[0].value.loc[
                app.dataframe[0].value["Cash movement"].str.startswith("Delivery 2: Batch"), "Date"
            ].item(), "5 February 2027")
            self.assertTrue(any("Pending Fiona’s review" in item.value for item in app.info))
            self.assertFalse(any(item.value.startswith("Decision:") for item in app.success))
            app.radio(key="decision_frequency").set_value("Single trial delivery").run()
            self.assertEqual([metric.value for metric in app.metric], ["£4,000.00", "£8,000.00", "£5,000.00"])
            self.assertTrue(any("larkhall-bar-fill larkhall-resize" in item.proto.body for item in app.get("html")))
            app.run()
            self.assertFalse(any("larkhall-bar-fill larkhall-resize" in item.proto.body for item in app.get("html")))
            self.assertTrue(any("£8,000.00 → £4,000.00" in item.proto.body for item in app.get("html")))
            self.assertFalse(app.dataframe[0].value["Cash movement"].str.startswith("Delivery 2:").any())
            self.assertFalse(any(item.value == repeat for item in app.markdown))
            next(widget for widget in app.number_input if "cash buffer" in widget.label).set_value(1000).run()
            self.assertTrue(any("Both scenarios support the same decision" in item.value for item in app.caption))
            self.assertTrue(any("Decision: This schedule passes" in item.value for item in app.success))

    def test_decision_consumes_offer_pricing_and_forecast_baseline(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", LARKHALL_REVIEW_DIR=directory):
            app = AppTest.from_file(str(PAGE.parents[1] / "app.py")).run()
            next(b for b in app.button if b.label == "Load sample WhatsApp message").click().run()
            next(b for b in app.button if b.label == "Apply to scenario").click().run()
            app.switch_page("pages/2_Pricing.py").run()
            app.number_input(key="quantity_False").set_value(30).run()
            app.switch_page("pages/3_Cash_Forecast.py").run()
            app.number_input(key="forecast_buffer_False").set_value(4500).run()
            app.switch_page("pages/5_Decision.py").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[1].value, "£585.00")
            self.assertTrue(any("Cash buffer: £4,500.00" in item.value for item in app.caption))
            self.assertTrue(any("90 days from" in item.value for item in app.caption))
            self.assertTrue(any("≈ **8.3×**" in item.value for item in app.markdown))
