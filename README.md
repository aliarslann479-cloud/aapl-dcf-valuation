# What is Apple's share price assuming? A DCF and reverse DCF

A discounted cash flow model of Apple Inc. in Python. It forecasts revenue, turns it into free cash flow, values three scenarios, and then runs the model backwards to find what the market price requires.

This is a learning project, not investment advice.

![Sample output](sample_chart.png)

## Result (data as of 11 December 2026)

| Scenario | Revenue growth, years 1 to 5 | FCF margin | Terminal growth | Value per share |
|---|---|---|---|---|
| Bear | 4%, then 3% | 22% | 2.5% | $112 |
| Base | 9% falling to 5% | 24% | 3.0% | $150 |
| Bull | 14% falling to 8% | 26% | 3.5% | $200 |

The market price was $339, above even the bull case.

To reach $339, changing one input of the base case at a time, the model needs **one** of these:

| Input | Required | For comparison |
|---|---|---|
| Revenue growth, every year for 5 years | 28% | 15% in FY2026, about 8% a year since FY2023 |
| FCF margin | 55% | 21% to 26% in FY2023 to FY2026 |
| WACC | 5.9% | 10-year Treasury yield of 4.9% |

## How to read this

The gap does not prove that the shares are overpriced. It says that the price and these assumptions cannot both be right. Possible explanations:

- Investors accept a much lower required return for Apple than CAPM gives here.
- Investors expect high growth for much longer than five years. This model drops to terminal growth after year five, which is a strong restriction for a company with a durable market position.
- The market is simply optimistic.

About three quarters of the value comes from the terminal value, so long-run assumptions matter more than the five-year forecast.

## Method

1. **Forecast:** revenue times an FCF margin. The margin is free cash flow minus stock-based compensation, because paying staff in shares is a real cost to shareholders.
2. **Discount rate:** WACC. Cost of equity comes from CAPM (current 10-year Treasury yield, Yahoo beta, 4.5% equity risk premium). Cost of debt is the Treasury yield plus a 0.7% spread, after tax.
3. **Terminal value:** Gordon growth formula on the year-five cash flow.
4. **Equity value:** enterprise value plus cash and securities, minus debt.
5. **Reverse DCF:** solve for the input that makes the value equal the market price.
6. **Sensitivity:** two tables, one for WACC and terminal growth, one for revenue growth and FCF margin.

The equity risk premium is close to the implied premium that [Aswath Damodaran](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/histimpl.html) estimated for the S&P 500 in 2026.

## Run

Requires Python 3.9 or newer and an internet connection.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python dcf_valuation.py
python -m unittest
```

Scenarios and assumptions are at the top of `dcf_valuation.py`. Market data changes daily, so your numbers will differ.

## Limitations

- Scenario inputs are judgement calls based on only four years of history, not a product-level revenue model.
- One constant margin is used for all five years.
- Cash flows are discounted as if received at the end of each year.
- Basic shares outstanding are used, and future buybacks are not modelled.
- Yahoo Finance free cash flow includes interest received and paid, so it is not strictly unlevered. Cash, securities and debt are also adjusted separately, which counts some interest twice.
- Yahoo Finance data is unofficial and may differ from company filings.
