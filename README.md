# AAPL DCF valuation

A five-year discounted cash flow model for Apple Inc., written in Python. It downloads financial data from Yahoo Finance, discounts forecast free cash flow and a terminal value at the WACC, and compares the result with the market price.

This is a learning project, not investment advice.

![Sample output](sample_chart.png)

The chart is a sample from December 2026. Results change with the market data.

## Run

Requires Python 3.9 or newer and an internet connection.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python dcf_valuation.py
```

The script prints the inputs, the forecast, the value per share and a sensitivity table, and saves `aapl_dcf_chart.png`. If a required value cannot be downloaded, it stops with an error.

## Method

- **Cost of equity:** CAPM, using the current 10-year Treasury yield, Yahoo's beta and a fixed equity risk premium.
- **Cost of debt:** interest expense divided by total debt, from the latest fiscal year for which Yahoo reports interest expense.
- **Weights:** market value of equity and book value of debt.
- **Terminal value:** Gordon growth formula on the year-five cash flow.
- **Equity value:** enterprise value plus cash, short-term investments and long-term securities, minus total debt.

## Assumptions

Edit these at the top of `dcf_valuation.py`.

| Assumption | Value |
|---|---|
| FCF growth, years 1 to 5 | 8%, 8%, 6%, 5%, 4% |
| Terminal growth | 3% |
| Equity risk premium | 5.7% |
| Tax rate | 15.5% |

## Limitations

- The growth rates are a judgement call, not derived from analyst estimates or a revenue model.
- The base is a single year of free cash flow, which can be unusually high or low.
- Stock-based compensation is not deducted from free cash flow, which raises the valuation.
- Cash flows are discounted as if received at the end of each year.
- Basic shares outstanding are used, not diluted.
- The terminal value makes up most of the result, so check the sensitivity table.
- Yahoo Finance data is unofficial and may differ from company filings.
