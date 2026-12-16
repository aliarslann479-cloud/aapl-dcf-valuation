"""Checks the valuation maths with numbers that can be verified by hand. No internet needed."""

import unittest
from datetime import date
from unittest import mock

import pandas as pd

import dcf_valuation as dcf

DATA = {"revenue": 100.0, "cash": 30.0, "securities": 20.0, "debt": 10.0, "shares": 10.0,
        "price": 40.0}


class ValuationTest(unittest.TestCase):
    def test_no_growth_equals_a_perpetuity(self):
        # A flat cash flow of 20 discounted at 10% forever is worth 20 / 0.10 = 200.
        result = dcf.value(DATA, wacc=0.10, growth=[0] * 5, margin=0.2, terminal_growth=0.0)
        self.assertAlmostEqual(result["enterprise"], 200.0)
        self.assertAlmostEqual(result["per_share"], (200 + 30 + 20 - 10) / 10)

    def test_wacc_must_exceed_terminal_growth(self):
        with self.assertRaises(ValueError):
            dcf.value(DATA, wacc=0.03, growth=[0] * 5, margin=0.2, terminal_growth=0.03)

    def test_reverse_dcf_reproduces_the_price(self):
        implied = dcf.reverse_dcf(DATA, wacc=0.10)
        base = dcf.SCENARIOS["Base"]
        result = dcf.value(DATA, 0.10, base["growth"], implied["margin"], base["terminal_growth"])
        self.assertAlmostEqual(result["per_share"], DATA["price"], places=6)

    def test_wacc_matches_a_hand_calculation(self):
        data = {"risk_free": 0.04, "beta": 1.2, "market_cap": 900.0, "debt": 100.0}
        equity = 0.04 + 1.2 * dcf.EQUITY_RISK_PREMIUM
        debt = (0.04 + dcf.DEBT_SPREAD) * (1 - dcf.TAX_RATE)
        self.assertAlmostEqual(dcf.compute_wacc(data), 0.9 * equity + 0.1 * debt)

    def test_operating_sensitivity_centre_is_the_base_case(self):
        base = dcf.SCENARIOS["Base"]
        table = dcf.operating_sensitivity(DATA, wacc=0.10)
        expected = dcf.value(DATA, 0.10, **base)["per_share"]
        self.assertAlmostEqual(table[0][base["margin"]], expected)
        self.assertGreater(table[0.01][base["margin"]], expected)


def fake_ticker(info):
    """Stand in for yfinance.Ticker with two fiscal years, newest first."""
    years = [pd.Timestamp("2026-09-30"), pd.Timestamp("2025-09-30")]

    def statement(**rows):
        return pd.DataFrame(list(rows.values()), index=[k.replace("_", " ") for k in rows], columns=years)

    stock = mock.Mock()
    stock.info = info
    stock.income_stmt = statement(Operating_Revenue=[120.0, 100.0])
    stock.cashflow = statement(Free_Cash_Flow=[36.0, 25.0], Stock_Based_Compensation=[6.0, 5.0])
    stock.balance_sheet = statement(Total_Debt=[10.0, 11.0], Investments_And_Advances=[20.0, 21.0],
                                    Cash_Cash_Equivalents_And_Short_Term_Investments=[30.0, 31.0])
    stock.history.return_value = pd.DataFrame({"Close": [4.5]})
    return stock


class FetchDataTest(unittest.TestCase):
    INFO = {"currentPrice": 40.0, "sharesOutstanding": 10.0, "marketCap": 400.0, "beta": 1.1}

    def test_uses_the_newest_year(self):
        with mock.patch.object(dcf.yf, "Ticker", return_value=fake_ticker(self.INFO)):
            data = dcf.fetch_data()
        self.assertEqual((data["revenue"], data["debt"], data["cash"], data["securities"]),
                         (120.0, 10.0, 30.0, 20.0))
        self.assertAlmostEqual(data["history"]["margin"].iloc[-1], 0.25)
        self.assertAlmostEqual(data["risk_free"], 0.045)
        self.assertEqual(data["fiscal_year_end"], date(2026, 9, 30))

    def test_missing_market_value_raises(self):
        info = {**self.INFO, "beta": None}
        with mock.patch.object(dcf.yf, "Ticker", return_value=fake_ticker(info)):
            with self.assertRaisesRegex(RuntimeError, "beta"):
                dcf.fetch_data()


if __name__ == "__main__":
    unittest.main()
