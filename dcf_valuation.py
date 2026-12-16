"""DCF valuation of Apple Inc. (AAPL) using data from Yahoo Finance.

Revenue is forecast first, then turned into free cash flow with a margin.
The script values three scenarios and also runs the model backwards to find
what the market price implies (a "reverse DCF").

Author: Ali Arslan
"""

from datetime import date

import matplotlib.pyplot as plt
import pandas as pd
import yfinance as yf

TICKER = "AAPL"
CHART_FILE = "aapl_dcf_chart.png"

# Discount rate assumptions
EQUITY_RISK_PREMIUM = 0.045  # close to Damodaran's implied premium in 2026
DEBT_SPREAD = 0.007          # extra yield over Treasuries for a very strong borrower
TAX_RATE = 0.17              # Apple's effective rate in FY2026

# Scenarios: revenue growth for years 1-5, FCF margin after stock-based
# compensation, and perpetual growth after year 5.
SCENARIOS = {
    "Bear": {"growth": [0.04, 0.03, 0.03, 0.03, 0.03], "margin": 0.22, "terminal_growth": 0.025},
    "Base": {"growth": [0.09, 0.08, 0.07, 0.06, 0.05], "margin": 0.24, "terminal_growth": 0.030},
    "Bull": {"growth": [0.14, 0.12, 0.10, 0.09, 0.08], "margin": 0.26, "terminal_growth": 0.035},
}


# ── Data ──────────────────────────────────────────────────────────────

def row(statement, label):
    """Return a statement row, newest year first, without empty years."""
    if label not in statement.index:
        raise RuntimeError(f"Yahoo Finance returned no '{label}' row.")
    values = statement.loc[label].dropna().sort_index(ascending=False)
    if values.empty:
        raise RuntimeError(f"Yahoo Finance returned no value for '{label}'.")
    return values.astype(float)


def fetch_data():
    """Download market and company data. Raises instead of using stale defaults."""
    stock = yf.Ticker(TICKER)
    info = stock.info
    missing = [k for k in ("currentPrice", "sharesOutstanding", "marketCap", "beta") if not info.get(k)]
    if missing:
        raise RuntimeError(f"Yahoo Finance returned no value for: {', '.join(missing)}")

    treasury = yf.Ticker("^TNX").history(period="5d")["Close"].dropna()
    if treasury.empty:
        raise RuntimeError("Could not download the 10-year Treasury yield (^TNX).")

    income, cashflow, balance = stock.income_stmt, stock.cashflow, stock.balance_sheet
    history = pd.DataFrame({
        "revenue": row(income, "Operating Revenue"),
        "fcf": row(cashflow, "Free Cash Flow"),
        "sbc": row(cashflow, "Stock Based Compensation"),
    }).dropna().sort_index()
    history["margin"] = (history["fcf"] - history["sbc"]) / history["revenue"]

    return {
        "price": info["currentPrice"],
        "shares": info["sharesOutstanding"],
        "market_cap": info["marketCap"],
        "beta": info["beta"],
        "risk_free": float(treasury.iloc[-1]) / 100,
        "history": history,
        "revenue": history["revenue"].iloc[-1],
        "retrieved": date.today(),
        "fiscal_year_end": history.index[-1].date(),
        "debt": row(balance, "Total Debt").iloc[0],
        "cash": row(balance, "Cash Cash Equivalents And Short Term Investments").iloc[0],
        "securities": row(balance, "Investments And Advances").iloc[0],
    }


# ── Model ─────────────────────────────────────────────────────────────

def compute_wacc(data):
    """Weighted average cost of capital; cost of equity from CAPM."""
    cost_of_equity = data["risk_free"] + data["beta"] * EQUITY_RISK_PREMIUM
    cost_of_debt = (data["risk_free"] + DEBT_SPREAD) * (1 - TAX_RATE)
    capital = data["market_cap"] + data["debt"]
    return data["market_cap"] / capital * cost_of_equity + data["debt"] / capital * cost_of_debt


def value(data, wacc, growth, margin, terminal_growth):
    """Forecast, discount at the end of each year and bridge to value per share."""
    if wacc <= terminal_growth:
        raise ValueError("WACC must be higher than terminal growth.")

    revenue, fcfs = data["revenue"], []
    for g in growth:
        revenue *= 1 + g
        fcfs.append(revenue * margin)

    pv_fcfs = [f / (1 + wacc) ** year for year, f in enumerate(fcfs, 1)]
    terminal = fcfs[-1] * (1 + terminal_growth) / (wacc - terminal_growth)
    pv_terminal = terminal / (1 + wacc) ** len(fcfs)
    enterprise = sum(pv_fcfs) + pv_terminal
    equity = enterprise + data["cash"] + data["securities"] - data["debt"]

    return {
        "fcfs": fcfs,
        "pv_fcfs": pv_fcfs,
        "pv_terminal": pv_terminal,
        "enterprise": enterprise,
        "equity": equity,
        "per_share": equity / data["shares"],
        "terminal_multiple": (1 + terminal_growth) / (wacc - terminal_growth),
    }


def solve(function, target, low, high):
    """Bisection for an increasing function. Returns None if the target is out of range."""
    if not function(low) <= target <= function(high):
        return None
    for _ in range(100):
        middle = (low + high) / 2
        if function(middle) < target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def reverse_dcf(data, wacc):
    """What must be true for the model to match the market price?

    Each answer changes one input and keeps the rest of the base case.
    """
    base = SCENARIOS["Base"]
    price = data["price"]

    def per_share(**changes):
        inputs = {"wacc": wacc, **base, **changes}
        return value(data, **inputs)["per_share"]

    return {
        "growth": solve(lambda g: per_share(growth=[g] * 5), price, -0.20, 1.00),
        "margin": solve(lambda m: per_share(margin=m), price, 0.0, 1.00),
        # value falls as WACC rises, so search on the negative of WACC
        "wacc": solve(lambda x: per_share(wacc=-x), price, -0.50, -(base["terminal_growth"] + 0.001)),
    }


# ── Output ────────────────────────────────────────────────────────────

def print_report(data, wacc, results, implied):
    bn = 1e9
    history = data["history"]
    print(f"\nDCF valuation: {TICKER}")
    print(f"Data: Yahoo Finance, retrieved {data['retrieved']}; "
          f"latest fiscal year ended {data['fiscal_year_end']}\n")
    print("History (fiscal years)")
    print("  Year   Revenue   Growth   FCF margin after SBC")
    growth = history["revenue"].pct_change()
    for date, line in history.iterrows():
        change = "" if pd.isna(growth[date]) else f"{growth[date]:.1%}"
        print(f"  {date.year}  ${line['revenue'] / bn:6.1f}B  {change:>7}   {line['margin']:.1%}")

    print("\nDiscount rate")
    print(f"  10-year Treasury yield  {data['risk_free']:.2%}")
    print(f"  Beta                    {data['beta']:.2f}")
    print(f"  Equity risk premium     {EQUITY_RISK_PREMIUM:.2%}")
    print(f"  WACC                    {wacc:.2%}")

    print(f"\nScenarios (market price ${data['price']:.2f})")
    print("  Name   Value/share   vs. price   Terminal value share of EV")
    for name, result in results.items():
        share = result["pv_terminal"] / result["enterprise"]
        gap = result["per_share"] / data["price"] - 1
        print(f"  {name:5}  ${result['per_share']:9.2f}   {gap:+8.1%}   {share:.0%}")

    multiple = results["Base"]["terminal_multiple"]
    print(f"  Base terminal value equals {multiple:.1f}x the year-5 free cash flow")

    print("\nReverse DCF: what the market price requires (one change to the base case)")
    for key, label in [("growth", "Revenue growth every year for 5 years"),
                       ("margin", "FCF margin"),
                       ("wacc", "WACC")]:
        answer = "not reachable" if implied[key] is None else f"{abs(implied[key]):.1%}"
        print(f"  {label:40} {answer}")


def print_sensitivity(data, wacc):
    base = SCENARIOS["Base"]
    terminal_rates = [base["terminal_growth"] + step for step in (-0.005, 0, 0.005)]
    print("\nBase case value per share by WACC (rows) and terminal growth (columns)")
    print("  WACC   " + "".join(f"{g:>10.1%}" for g in terminal_rates))
    for w in (wacc + step for step in (-0.015, -0.0075, 0, 0.0075, 0.015)):
        cells = "".join(
            f"{value(data, w, base['growth'], base['margin'], g)['per_share']:>10.2f}" for g in terminal_rates
        )
        print(f"  {w:6.2%} {cells}")


def operating_sensitivity(data, wacc):
    """Value per share when base case growth and margin are shifted up or down."""
    base = SCENARIOS["Base"]
    steps = (-0.02, -0.01, 0, 0.01, 0.02)
    return {
        growth_step: {
            base["margin"] + margin_step: value(
                data, wacc, [g + growth_step for g in base["growth"]],
                base["margin"] + margin_step, base["terminal_growth"])["per_share"]
            for margin_step in steps
        }
        for growth_step in steps
    }

def print_operating_sensitivity(data, wacc):
    table = operating_sensitivity(data, wacc)
    print("\nValue per share by change in yearly revenue growth (rows) and FCF margin (columns)")
    print("  Growth  " + "".join(f"{margin:>10.0%}" for margin in table[0]))
    for step, cells in table.items():
        print(f"  {step * 100:+3.0f} pts " + "".join(f"{v:>10.2f}" for v in cells.values()))

def plot(data, wacc, results):
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5))
    history = data["history"]
    last_year = history.index[-1].year

    years = [d.year for d in history.index]
    left.plot(years, history["revenue"] / 1e9, color="black", marker="o", label="Actual")
    for (name, result), color in zip(results.items(), ["#e76f51", "#264653", "#2a9d8f"]):
        margin = SCENARIOS[name]["margin"]
        forecast = [data["revenue"]] + [f / margin for f in result["fcfs"]]
        left.plot(range(last_year, last_year + len(forecast)), [v / 1e9 for v in forecast],
                  color=color, linestyle="--", label=name)
    left.set_title("Revenue: history and scenarios")
    left.set_ylabel("USD billions")
    left.xaxis.get_major_locator().set_params(integer=True)
    left.legend()

    bars = right.bar(list(results), [r["per_share"] for r in results.values()],
                     color=["#e76f51", "#264653", "#2a9d8f"], width=0.55)
    right.bar_label(bars, fmt="$%.0f", padding=2)
    right.axhline(data["price"], color="black", linestyle=":", label=f"Market price ${data['price']:.0f}")
    right.set_title("Value per share by scenario")
    right.set_ylim(0, max(data["price"], results["Bull"]["per_share"]) * 1.2)
    right.legend()

    for ax in (left, right):
        ax.spines[["top", "right"]].set_visible(False)

    fig.suptitle(f"{TICKER} DCF  |  WACC {wacc:.2%}")
    fig.tight_layout()
    fig.savefig(CHART_FILE, dpi=150)
    print(f"\nChart saved to {CHART_FILE}")
    plt.show()


def main():
    data = fetch_data()
    wacc = compute_wacc(data)
    results = {name: value(data, wacc, **inputs) for name, inputs in SCENARIOS.items()}
    print_report(data, wacc, results, reverse_dcf(data, wacc))
    print_sensitivity(data, wacc)
    print_operating_sensitivity(data, wacc)
    plot(data, wacc, results)


if __name__ == "__main__":
    main()
