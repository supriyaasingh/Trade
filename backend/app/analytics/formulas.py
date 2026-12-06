"""Financial formulas. Each returns a :class:`FormulaResult` holding the value, the formula, the
formula with the actual numbers substituted, and a plain-English reading, so the UI can teach
the user how each number was reached."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


def inr(x: float, decimals: int = 0) -> str:
    """Indian digit grouping: 100000 -> '1,00,000'."""
    neg = x < 0
    x = abs(x)
    s = f"{x:.{decimals}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    out = whole + (f".{frac}" if frac else "")
    return f"-{out}" if neg else out


@dataclass
class FormulaResult:
    key: str
    name: str
    value: float | None
    unit: str
    formula: str
    substituted: str
    interpretation: str
    inputs: dict = field(default_factory=dict)
    caveat: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _na(key: str, name: str, unit: str, formula: str, reason: str, inputs: dict | None = None) -> FormulaResult:
    return FormulaResult(key, name, None, unit, formula, "Not computable", reason, inputs or {})


def order_book_imbalance(buy_qty: float, sell_qty: float) -> FormulaResult:
    f = "OBI = (Buy Quantity - Sell Quantity) / (Buy Quantity + Sell Quantity)"
    total = buy_qty + sell_qty
    if total <= 0:
        return _na("obi", "Order Book Imbalance", "ratio", f, "No pending orders in the book.")
    v = (buy_qty - sell_qty) / total
    side = "buyers" if v > 0 else "sellers"
    return FormulaResult(
        "obi", "Order Book Imbalance", round(v, 4), "ratio", f,
        f"({inr(buy_qty)} - {inr(sell_qty)}) / ({inr(buy_qty)} + {inr(sell_qty)}) = {v:.4f} ({v * 100:.2f}%)",
        f"Pending {side} outnumber the other side by {abs(v) * 100:.1f}% of the visible book. "
        "This shows pending interest at this moment, not completed trades.",
        {"buy_qty": buy_qty, "sell_qty": sell_qty},
        caveat="Orders can be modified or cancelled at any time, so an imbalance does not prove that the price will rise.",
    )


def cagr(begin: float, end: float, years: float, label: str = "Revenue") -> FormulaResult:
    f = f"CAGR = (Ending {label} / Beginning {label})^(1/n) - 1"
    if begin <= 0 or end <= 0 or years <= 0:
        return _na("cagr", f"{label} CAGR", "%", f, "CAGR needs positive beginning and ending values.",
                   {"begin": begin, "end": end, "years": years})
    v = (end / begin) ** (1 / years) - 1
    return FormulaResult(
        "cagr", f"{label} CAGR", round(v * 100, 2), "%", f,
        f"({inr(end)} / {inr(begin)})^(1/{years:g}) - 1 = {v * 100:.2f}%",
        f"{label} grew at an average of {v * 100:.1f}% a year over {years:g} years (smoothed; individual years vary).",
        {"begin": begin, "end": end, "years": years},
    )


def roe(net_profit: float, equity_begin: float, equity_end: float) -> FormulaResult:
    f = "ROE = Net Profit / Average Shareholders' Equity x 100"
    avg = (equity_begin + equity_end) / 2
    if avg <= 0:
        return _na("roe", "Return on Equity", "%", f, "Shareholders' equity is zero or negative.")
    v = net_profit / avg * 100
    return FormulaResult(
        "roe", "Return on Equity", round(v, 2), "%", f,
        f"{inr(net_profit)} / (({inr(equity_begin)} + {inr(equity_end)}) / 2) x 100 = {v:.2f}%",
        f"The company earned Rs {v:.1f} of profit for every Rs 100 of shareholders' money. "
        "Above 15% is generally considered good, but high debt can inflate ROE.",
        {"net_profit": net_profit, "equity_begin": equity_begin, "equity_end": equity_end},
    )


def roce(ebit: float, ce_begin: float, ce_end: float) -> FormulaResult:
    f = "ROCE = EBIT / Average Capital Employed x 100"
    avg = (ce_begin + ce_end) / 2
    if avg <= 0:
        return _na("roce", "Return on Capital Employed", "%", f, "Capital employed is zero or negative.")
    v = ebit / avg * 100
    return FormulaResult(
        "roce", "Return on Capital Employed", round(v, 2), "%", f,
        f"{inr(ebit)} / (({inr(ce_begin)} + {inr(ce_end)}) / 2) x 100 = {v:.2f}%",
        f"Operating profit was {v:.1f}% of all capital used (equity plus debt). "
        "Comparing ROCE with the cost of borrowing shows whether growth creates value.",
        {"ebit": ebit, "ce_begin": ce_begin, "ce_end": ce_end},
    )


def debt_to_equity(total_debt: float, equity: float) -> FormulaResult:
    f = "D/E = Total Debt / Shareholders' Equity"
    if equity <= 0:
        return _na("de", "Debt-to-Equity", "x", f, "Equity is zero or negative: the balance sheet is stressed.")
    v = total_debt / equity
    level = "low" if v < 0.5 else "moderate" if v < 1.0 else "high"
    return FormulaResult(
        "de", "Debt-to-Equity", round(v, 2), "x", f,
        f"{inr(total_debt)} / {inr(equity)} = {v:.2f}",
        f"The company carries Rs {v:.2f} of debt per Rs 1 of equity ({level}).",
        {"total_debt": total_debt, "equity": equity},
    )


def free_cash_flow(ocf: float, capex: float) -> FormulaResult:
    f = "FCF = Operating Cash Flow - Capital Expenditure"
    v = ocf - capex
    return FormulaResult(
        "fcf", "Free Cash Flow", round(v, 2), "Rs cr", f,
        f"{inr(ocf)} - {inr(capex)} = {inr(v)}",
        "Cash left after running and investing in the business. "
        + ("Positive FCF can fund dividends, buybacks or debt repayment." if v > 0
           else "Negative FCF means the business needs outside funding or cash reserves to grow."),
        {"ocf": ocf, "capex": capex},
    )


def pe_ratio(price: float, eps: float) -> FormulaResult:
    f = "P/E = Share Price / Earnings Per Share"
    if eps <= 0:
        return _na("pe", "Price-to-Earnings", "x", f, "EPS is zero or negative, so P/E is not meaningful.",
                   {"price": price, "eps": eps})
    v = price / eps
    return FormulaResult(
        "pe", "Price-to-Earnings", round(v, 2), "x", f,
        f"{price:,.2f} / {eps:,.2f} = {v:.2f}",
        f"Investors pay Rs {v:.1f} for every Rs 1 of annual (trailing) earnings. "
        "Compare with the company's own history and with peers, not with an absolute number.",
        {"price": price, "eps": eps},
    )


def peg_ratio(pe: float | None, growth_pct: float | None) -> FormulaResult:
    f = "PEG = P/E Ratio / Expected Earnings Growth Rate (%)"
    if pe is None or growth_pct is None or growth_pct <= 0:
        return _na("peg", "PEG Ratio", "x", f, "Needs a positive P/E and positive expected growth.",
                   {"pe": pe, "growth_pct": growth_pct})
    v = pe / growth_pct
    return FormulaResult(
        "peg", "PEG Ratio", round(v, 2), "x", f,
        f"{pe:.2f} / {growth_pct:.2f} = {v:.2f}",
        "Below 1 can suggest the price has not caught up with growth; above 2 suggests high expectations are priced in.",
        {"pe": pe, "growth_pct": growth_pct},
        caveat="Here 'expected growth' is the trailing 3-year profit CAGR used as a proxy, not a forecast.",
    )


def risk_reward(entry: float, stop: float, target: float) -> FormulaResult:
    f = "Risk/Reward = (Target Price - Entry Price) / (Entry Price - Stop-Loss)"
    risk = entry - stop
    if risk <= 0:
        return _na("rr", "Risk/Reward", "x", f, "Stop-loss must be below the entry price for a long setup.")
    v = (target - entry) / risk
    return FormulaResult(
        "rr", "Risk/Reward", round(v, 2), "x", f,
        f"({target:,.2f} - {entry:,.2f}) / ({entry:,.2f} - {stop:,.2f}) = {v:.2f}",
        f"For every Rs 1 risked, the setup aims for Rs {v:.2f}. "
        f"A {v:.1f}:1 setup needs to be right roughly {100 / (1 + v):.0f}% of the time to break even before costs.",
        {"entry": entry, "stop": stop, "target": target},
    )


def market_cap(price: float, shares: float) -> float:
    """Market capitalisation in Rs crore."""
    return price * shares / 1e7


def enterprise_value(mcap_cr: float, debt_cr: float, cash_cr: float) -> float:
    return mcap_cr + debt_cr - cash_cr
