from datetime import date
from decimal import Decimal
from pathlib import Path
from runpy import run_path
from unittest import TestCase

from streamlit.testing.v1 import AppTest


PAGE = Path(__file__).resolve().parents[1] / "pages" / "3_Cash_Forecast.py"
forecast = run_path(str(PAGE))
CashEvent = forecast["CashEvent"]
daily_balances = forecast["daily_balances"]


class CashForecastTest(TestCase):
    def test_repeat_funding_breach_requires_an_additional_batch_and_actual_shortfall(self):
        app = AppTest.from_file(str(PAGE)).run()
        app.radio[0].set_value("Illustrative repeat-delivery test case").run()
        self.assertFalse(app.exception)
        report = app.session_state["steamline_cash_forecast"]
        alert = report["review"][60]
        self.assertEqual((alert["date"], alert["first_balance"], alert["balance"], alert["shortfall"]),
                         (date(2027, 2, 5), Decimal(5000), Decimal(1000), Decimal(2000)))
        self.assertEqual([event.description for event in alert["payments"]],
                         ["Delivery 1: Steamline cost paid", "Payroll", "Delivery 2: Steamline cost paid"])
        app.number_input(key="forecast_buffer_True").set_value(6000).run()
        worse = app.session_state["steamline_cash_forecast"]["review"][60]
        self.assertEqual((worse["first_shortfall"], worse["shortfall"], worse["worsening"]),
                         (Decimal(1000), Decimal(5000), Decimal(4000)))
        app.number_input(key="forecast_buffer_True").set_value(1000).run()
        self.assertEqual(app.session_state["steamline_cash_forecast"]["review"], {})
        app.number_input(key="forecast_buffer_True").set_value(3000).run()
        app.checkbox[0].uncheck().run()
        self.assertEqual(app.session_state["steamline_cash_forecast"]["review"], {})
        self.assertEqual(app.session_state["steamline_cash_forecast"]["terms"][60]["lowest"], Decimal(5000))

    def test_forecast_consumes_sourced_dates_amounts_and_status_from_other_pages(self):
        app = AppTest.from_file(str(PAGE.parents[1] / "app.py")).run()
        app.checkbox[0].check().run()
        app.date_input[0].set_value(date(2027, 1, 25)).run()
        next(button for button in app.button if button.label == "Load sample WhatsApp message").click().run()
        next(button for button in app.button if button.label == "Apply to scenario").click().run()
        app.switch_page("pages/2_Pricing.py").run()
        self.assertFalse(app.exception)
        app.switch_page("pages/3_Cash_Forecast.py").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[0].value["Date"].tolist(), ["26 March 2027", "25 April 2027"])
        schedule = next(item for item in app.expander if item.label.startswith("Offer evidence"))
        self.assertTrue(any("delivered weekly" in item.value for item in schedule.markdown))
        supplier_table = next(table.value for table in app.dataframe
                              if "Description" in table.value and "Delivery 1: Green beans" in table.value["Description"].tolist())
        beans = supplier_table.loc[supplier_table["Description"] == "Delivery 1: Green beans"].iloc[0]
        self.assertEqual((beans["Date"], beans["Cash amount (£)"]), ("24 February 2027", "-£280.00"))
        self.assertIn("Assumed", beans["Source"])
        self.assertTrue(any("Courier" in item.value and "amount unknown" in item.value for item in app.warning))
        self.assertFalse(any("£6,000.00" in amount for amount in supplier_table["Cash amount (£)"]))

    def test_illustrative_march_to_may_cash_gap(self):
        opening = Decimal(10000)
        minimum = Decimal(4000)
        start, end = date(2027, 3, 1), date(2027, 5, 2)
        wages = CashEvent(date(2027, 3, 5), "Wages", Decimal(-4000), "Illustrative")
        cost = CashEvent(date(2027, 3, 3), "Steamline cost", Decimal(-3000), "Illustrative")
        receipt = CashEvent(end, "Steamline payment", Decimal(5000), "Illustrative")
        baseline = daily_balances(opening, start, end, [wages])
        with_order = daily_balances(opening, start, end, [wages, cost, receipt])
        self.assertEqual(min(day.closing for day in baseline), 6000)
        lowest = min(with_order, key=lambda day: day.closing)
        self.assertEqual(lowest.date, date(2027, 3, 5))
        self.assertEqual(lowest.closing, 3000)
        self.assertEqual(minimum - lowest.closing, 1000)
        self.assertEqual(lowest.events, [wages])
        self.assertEqual(with_order[-1].closing, 8000)

        revised_receipt = forecast["shift_receipts"]([cost, receipt], 30)[1]
        revised_end = date(2027, 6, 1)
        self.assertEqual(revised_receipt.date, revised_end)
        original = daily_balances(opening, start, revised_end, [wages, cost, receipt])
        revised = daily_balances(opening, start, revised_end, [wages, cost, revised_receipt])
        summary = forecast["forecast_summary"]
        self.assertEqual(summary(original, minimum),
                         {"lowest": Decimal(3000), "date": date(2027, 3, 5), "days_below": 58})
        self.assertEqual(summary(revised, minimum),
                         {"lowest": Decimal(3000), "date": date(2027, 3, 5), "days_below": 88})
        self.assertEqual(summary(revised, Decimal(3000))["days_below"], 0)

    def test_repeat_deliveries_use_terms_unless_overridden_and_extend_forecast(self):
        columns = ["Delivery", "Cost paid on", "Cost paid (£)", "Invoice date",
                   "Invoice value (£)", "Payment date override"]
        dates = [columns[1], columns[3], columns[5]]
        start, march_3, march_10, june_1 = (
            date(2027, 3, 1), date(2027, 3, 3), date(2027, 3, 10), date(2027, 6, 1),
        )
        frame = forecast["to_editor"]([
            ("First", march_3, 3000, march_3, 5000, None),
            ("Second", march_10, 3000, march_10, 5000, june_1),
        ], columns, dates)
        events = forecast["steamline_events"](frame, start, 60)
        self.assertEqual(events[1].date, date(2027, 5, 2))
        self.assertEqual(events[3].date, june_1)
        balances = daily_balances(Decimal(10000), start, date(2027, 3, 31), events)
        self.assertEqual(min(day.closing for day in balances), 4000)
        self.assertEqual((balances[-1].date, balances[-1].closing), (june_1, 14000))
        revised = forecast["shift_receipts"](events, 30)
        self.assertEqual(revised[::2], events[::2])
        self.assertEqual([receipt.amount for receipt in revised[1::2]], [5000, 5000])
        self.assertEqual([receipt.date for receipt in revised[1::2]],
                         [date(2027, 6, 1), date(2027, 7, 1)])
        revised_balances = daily_balances(Decimal(10000), start, date(2027, 3, 31), revised)
        self.assertEqual((revised_balances[-1].date, revised_balances[-1].closing), (date(2027, 7, 1), 14000))

    def test_real_bank_close_and_scenario_result(self):
        close = forecast["latest_closing_balance"](forecast["RECORDS"] / "bank")
        self.assertEqual((close.amount, close.date, close.file.name, close.row),
                         (Decimal("20779.62"), date(2026, 11, 30), "2026-11.csv", 77))
        app = AppTest.from_file(str(PAGE)).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Forecast starts 1 December 2026" in item.value for item in app.caption))
        self.assertEqual([item.value for item in app.metric],
                         ["£20,779.62", "-£5,277.28", "-£12,777.28", "-£17,277.28"])
        app.selectbox[0].select_index(1).run()
        self.assertEqual(app.dataframe[0].value["Date"].tolist(), ["19 March 2027", "18 April 2027"])
        app.number_input(key="forecast_payment_days_90").set_value(100).run()
        self.assertEqual(app.dataframe[0].value["Date"].tolist(), ["19 March 2027", "28 April 2027"])
