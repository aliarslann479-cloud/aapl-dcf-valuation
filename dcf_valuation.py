"""DCF valuation of Apple Inc. (AAPL) using data from Yahoo Finance.

Author: Ali Arslan
"""

import matplotlib.pyplot as plt
import pandas as pd
import yfinance as yf

# Assumptions (edit these)
TICKER = "AAPL"
EQUITY_RISK_PREMIUM = 0.057
TAX_RATE = 0.155
TERMINAL_GROWTH = 0.03
FCF_GROWTH = [0.08, 0.08, 0.06, 0.05, 0.04]  # years 1-5
CHART_FILE = "aapl_dcf_chart.png"


def latest(statement, label):
    """Return (period, value) for the most recent non-empty entry of a statement row."""
    if label not in statement.index:
        raise RuntimeError(f"Yahoo Finance returned no '{label}' row.")
    values = statement.loc[label].dropna().sort_index(ascending=False)
    if values.empty:
        raise RuntimeError(f"Yahoo Finance returned no value for '{label}'.")
    return values.index[0], float(values.iloc[0])


def fetch_inputs():
    """Download market and balance sheet data. Raises instead of using stale defaults."""
    stock = yf.Ticker(TICKER)
    info = stock.info
    missing = [k for k in ("currentPrice", "sharesOutstanding", "marketCap", "beta") if not info.get(k)]
    if missing:
        raise RuntimeError(f"Yahoo Finance returned no value for: {', '.join(missing)}")

    treasury = yf.Ticker("^TNX").history(period="5d")["Close"].dropna()
    if treasury.empty:
        raise RuntimeError("Could not download the 10-year Treasury yield (^TNX).")

    cashflow, balance = stock.cashflow, stock.balance_sheet
    fcf_period, fcf = latest(cashflow, "Free Cash Flow")

    # Apple has not reported interest expense separately in recent filings on Yahoo,
    # so use the latest year that has it, divided by that same year's debt.
    interest_period, interest = latest(stock.financials, "Interest Expense")
    debt_that_year = balance.loc["Total Debt", interest_period]
    if pd.isna(debt_that_year) or debt_that_year <= 0:
        raise RuntimeError(f"No total debt for {interest_period.date()}.")

    return {
        "price": info["currentPrice"],
        "shares": info["sharesOutstanding"],
        "market_cap": info["marketCap"],
        "beta": info["beta"],
        "risk_free": float(treasury.iloc[-1]) / 100,
        "fcf": fcf,
        "fcf_period": fcf_period.date(),
        "debt": latest(balance, "Total Debt")[1],
        "cash": latest(balance, "Cash Cash Equivalents And Short Term Investments")[1],
        "long_term_securities": latest(balance, "Investments And Advances")[1],
        "cost_of_debt": abs(interest) / float(debt_that_year),
        "cost_of_debt_period": interest_period.date(),
    }


def compute_wacc(data):
    cost_of_equity = data["risk_free"] + data["beta"] * EQUITY_RISK_PREMIUM
    after_tax_cost_of_debt = data["cost_of_debt"] * (1 - TAX_RATE)
    capital = data["market_cap"] + data["debt"]
    return (
        data["market_cap"] / capital * cost_of_equity
        + data["debt"] / capital * after_tax_cost_of_debt
    )


def value(data, wacc, terminal_growth):
    """Discount the forecast (end-of-year convention) and return the valuation."""
    if data["fcf"] <= 0:
        raise ValueError("A growth-based DCF needs a positive base free cash flow.")
    if wacc <= terminal_growth:
        raise ValueError("WACC must be higher than terminal growth.")

    fcfs, fcf = [], data["fcf"]
    for growth in FCF_GROWTH:
        fcf *= 1 + growth
        fcfs.append(fcf)

    pv_fcfs = [f / (1 + wacc) ** year for year, f in enumerate(fcfs, 1)]
    terminal = fcfs[-1] * (1 + terminal_growth) / (wacc - terminal_growth)
    pv_terminal = terminal / (1 + wacc) ** len(fcfs)
    enterprise = sum(pv_fcfs) + pv_terminal
    equity = enterprise + data["cash"] + data["long_term_securities"] - data["debt"]

    return {
        "fcfs": fcfs,
        "pv_fcfs": pv_fcfs,
        "pv_terminal": pv_terminal,
        "enterprise": enterprise,
        "equity": equity,
        "per_share": equity / data["shares"],
    }


def print_report(data, wacc, result):
    bn = 1e9
    print(f"\nDCF valuation: {TICKER}\n")
    print("Inputs")
    print(f"  Market price            ${data['price']:,.2f}")
    print(f"  Shares outstanding      {data['shares'] / bn:.2f}B")
    print(f"  Beta                    {data['beta']:.2f}")
    print(f"  10-year Treasury yield  {data['risk_free']:.2%}")
    print(f"  Equity risk premium     {EQUITY_RISK_PREMIUM:.2%}")
    print(f"  Cost of debt            {data['cost_of_debt']:.2%} (FY ending {data['cost_of_debt_period']})")
    print(f"  Free cash flow          ${data['fcf'] / bn:.2f}B (FY ending {data['fcf_period']})")
    print(f"  Total debt              ${data['debt'] / bn:.2f}B")
    print(f"  Cash + short-term inv.  ${data['cash'] / bn:.2f}B")
    print(f"  Long-term securities    ${data['long_term_securities'] / bn:.2f}B")
    print(f"  WACC                    {wacc:.2%}")

    print("\nForecast")
    for year, (growth, fcf, pv) in enumerate(zip(FCF_GROWTH, result["fcfs"], result["pv_fcfs"]), 1):
        print(f"  Year {year}  growth {growth:5.1%}  FCF ${fcf / bn:7.2f}B  PV ${pv / bn:7.2f}B")

    share_of_terminal = result["pv_terminal"] / result["enterprise"]
    print("\nResult")
    print(f"  PV of terminal value    ${result['pv_terminal'] / bn:,.2f}B ({share_of_terminal:.0%} of EV)")
    print(f"  Enterprise value        ${result['enterprise'] / bn:,.2f}B")
    print(f"  Equity value            ${result['equity'] / bn:,.2f}B")
    print(f"  Value per share         ${result['per_share']:.2f}")
    print(f"  vs. market price        {result['per_share'] / data['price'] - 1:+.1%}")


def print_sensitivity(data, wacc):
    growth_rates = [TERMINAL_GROWTH + step for step in (-0.005, 0, 0.005)]
    print("\nValue per share by WACC (rows) and terminal growth (columns)")
    print("  WACC   " + "".join(f"{g:>10.1%}" for g in growth_rates))
    for w in (wacc + step for step in (-0.01, -0.005, 0, 0.005, 0.01)):
        cells = "".join(f"{value(data, w, g)['per_share']:>10.2f}" for g in growth_rates)
        print(f"  {w:6.2%} {cells}")


def plot(data, wacc, result):
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5))

    labels = [f"Year {i}" for i in range(1, len(FCF_GROWTH) + 1)] + ["Terminal"]
    values = [v / 1e9 for v in result["pv_fcfs"] + [result["pv_terminal"]]]
    bars = left.bar(labels, values, color=["#2a9d8f"] * len(FCF_GROWTH) + ["#264653"])
    left.bar_label(bars, labels=[f"${v:,.0f}B" for v in values], padding=2)
    left.set_title("Present value by component")
    left.set_ylabel("USD billions")

    bars = right.bar(["DCF value", "Market price"], [result["per_share"], data["price"]],
                     color=["#2a9d8f", "#264653"], width=0.5)
    right.bar_label(bars, fmt="$%.2f", padding=2)
    right.set_title("Value per share")
    right.set_ylabel("USD")

    for ax in (left, right):
        ax.margins(y=0.1)
        ax.spines[["top", "right"]].set_visible(False)

    fig.suptitle(f"{TICKER} DCF  |  WACC {wacc:.2%}  |  terminal growth {TERMINAL_GROWTH:.1%}")
    fig.tight_layout()
    fig.savefig(CHART_FILE, dpi=150)
    print(f"\nChart saved to {CHART_FILE}")
    plt.show()


def main():
    data = fetch_inputs()
    wacc = compute_wacc(data)
    result = value(data, wacc, TERMINAL_GROWTH)
    print_report(data, wacc, result)
    print_sensitivity(data, wacc)
    plot(data, wacc, result)


if __name__ == "__main__":
    main()
