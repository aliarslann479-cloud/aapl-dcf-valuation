"""Checks the valuation maths with numbers that can be verified by hand. No internet needed."""

import unittest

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


if __name__ == "__main__":
    unittest.main()
