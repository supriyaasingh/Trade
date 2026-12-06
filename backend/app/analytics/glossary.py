"""Plain-English explanations behind every 'Learn more' button."""

from __future__ import annotations

G: dict[str, dict] = {}


def _e(key: str, title: str, short: str, detail: str, formula: str | None = None, read: str | None = None,
       pitfalls: str | None = None, example: str | None = None) -> None:
    G[key] = {"key": key, "title": title, "short": short, "detail": detail, "formula": formula,
              "how_to_read": read, "pitfalls": pitfalls, "example": example}


# ---- growth & profitability
_e("cagr", "CAGR (Compound Annual Growth Rate)", "The smoothed yearly growth rate between two values.",
   "CAGR tells you the constant yearly rate that would take a starting value to an ending value over n years.",
   "CAGR = (Ending Value / Beginning Value)^(1/n) - 1",
   "Revenue CAGR above 15% for a large company, or above 20% for a smaller one, is strong.",
   "It hides the path: a company can have one great year and four poor ones and still show a good CAGR.",
   "Revenue grew from Rs 1,000 cr to Rs 1,611 cr in 5 years: (1611/1000)^(1/5) - 1 = 10.0% a year.")
_e("consistency", "Growth consistency", "How often the company grew year over year.",
   "The share of years in which revenue was higher than the year before. Consistent growers are easier to value and usually better managed.",
   "Consistency = years with revenue growth / years compared", "100% means growth every year.")
_e("yoy", "Year-on-year (YoY) growth", "Change versus the same period last year.",
   "Quarterly results are compared with the same quarter a year earlier to remove seasonal effects (festive demand, monsoon and so on).",
   "YoY = (This quarter / Same quarter last year) - 1",
   pitfalls="Growth off a very small or negative base produces huge percentages that mean little.")
_e("operating_margin", "Operating (EBIT) margin", "How much operating profit each rupee of sales generates.",
   "EBIT is earnings before interest and tax. Expanding margins mean the business gains pricing power or efficiency; shrinking margins can signal competition or cost pressure.",
   "EBIT margin = EBIT / Revenue x 100")
_e("roe", "ROE (Return on Equity)", "Profit generated per rupee of shareholders' money.",
   "ROE measures how efficiently a company uses the capital its owners have invested.",
   "ROE = Net Profit / Average Shareholders' Equity x 100",
   "Consistently above 15% is good; above 20% is excellent.",
   "Debt boosts ROE because it shrinks equity. Always check ROE together with debt-to-equity.")
_e("roce", "ROCE (Return on Capital Employed)", "Operating profit per rupee of all capital, debt included.",
   "ROCE shows whether the business earns more than its capital costs. Because it includes debt, it is harder to flatter than ROE.",
   "ROCE = EBIT / Average Capital Employed x 100 (Capital employed = Equity + Debt)",
   "ROCE above the cost of capital (roughly 11-13% in India) means growth creates value.",
   "Not meaningful for banks and NBFCs, whose raw material is borrowed money.")
_e("de", "Debt-to-Equity (D/E)", "How much debt the company carries for each rupee of equity.",
   "Leverage magnifies results in both directions. Low debt gives a company room to survive downturns.",
   "D/E = Total Debt / Shareholders' Equity",
   "Below 0.5 is conservative; above 1.0 deserves scrutiny for non-financial companies.",
   "Lenders (banks, NBFCs) naturally have high D/E; use capital adequacy and asset quality for them instead.")
_e("interest_coverage", "Interest coverage", "How many times operating profit covers interest costs.",
   "Low coverage means a small profit drop could make interest hard to pay. StockMind estimates interest as 8.5% of debt when interest expense is not supplied.",
   "Interest coverage = EBIT / Interest expense", "Above 5x is comfortable; below 2x is risky.")
_e("fcf", "Free Cash Flow (FCF)", "Cash left after running and investing in the business.",
   "FCF can fund dividends, buybacks, acquisitions or debt repayment. Persistent negative FCF means growth depends on outside money.",
   "FCF = Operating Cash Flow - Capital Expenditure")
_e("cash_conversion", "Cash conversion", "Whether reported profit turns into actual cash.",
   "Operating cash flow divided by net profit. Well below 1 for several years can signal aggressive accounting or rising receivables.",
   "Cash conversion = Operating Cash Flow / Net Profit", "Around 1x or higher is healthy.")
_e("fcf_yield", "FCF yield", "Free cash flow as a percentage of market value.",
   "Like an earnings yield, but based on cash. A higher yield means you pay less for each rupee of cash the business generates.",
   "FCF yield = FCF / Market Cap x 100")

# ---- valuation
_e("pe", "P/E (Price-to-Earnings)", "How much investors pay for each rupee of annual earnings.",
   "StockMind uses trailing twelve-month (TTM) EPS. P/E must be compared with the company's own history, its peers and its growth rate.",
   "P/E = Share Price / Earnings Per Share",
   "A P/E below its history and peers can signal value, or a business in decline.",
   "Meaningless for loss-making companies; distorted by one-off gains or losses.")
_e("peg", "PEG ratio", "P/E adjusted for growth.",
   "Divides P/E by the earnings growth rate. StockMind uses trailing 3-year profit CAGR as a proxy because it does not invent forecasts.",
   "PEG = P/E / Earnings growth rate (%)", "Below 1 can be attractive; above 2 means rich expectations.",
   "Past growth may not continue.")
_e("ev_ebit", "EV / EBIT", "Valuation of the whole business, debt included.",
   "Enterprise value (market cap + debt - cash) divided by operating profit. Unlike P/E, it is not affected by how the company is financed.",
   "EV/EBIT = (Market Cap + Debt - Cash) / EBIT")
_e("pb", "Price-to-Book (P/B)", "Price relative to the accounting value of equity.",
   "Most useful for banks and asset-heavy businesses.", "P/B = Share Price / Book Value Per Share")
_e("market_cap", "Market capitalisation", "The total market value of all shares.",
   "Market cap is the true 'size' and price of the company. A low share price does NOT make a company cheap.",
   "Market Cap = Share Price x Shares Outstanding",
   "Large, mid and small caps are defined by ranking (SEBI: top 100 = large, 101-250 = mid, the rest = small).")
_e("enterprise_value", "Enterprise value (EV)", "What it would cost to buy the whole business.",
   "Adds debt and subtracts cash from market cap.", "EV = Market Cap + Total Debt - Cash")
_e("shares_outstanding", "Shares outstanding", "The number of shares the company has issued.",
   "Explains why a share price alone means nothing: two companies with the same value can have very different share prices if their share counts differ.")
_e("dividend_yield", "Dividend yield", "Annual dividend as a percentage of the share price.", "Dividend yield = DPS / Price x 100")
_e("free_float", "Free-float market cap", "Market value of shares available for public trading.",
   "Excludes promoter and other locked-in holdings. NSE indices are weighted by free-float market cap, so it decides index eligibility.",
   "Free-float m-cap = Market Cap x Free-float %")

# ---- ownership & governance
_e("institutional", "Institutional holding (FII + DII)", "Shares owned by foreign and domestic institutions.",
   "Rising institutional ownership often reflects professional research. Quarterly shareholding filings reveal changes with a lag.",
   pitfalls="Institutions can be wrong, and they can sell as quickly as they buy.")
_e("promoter", "Promoter holding", "Shares held by the founders or controlling group.",
   "High, stable promoter holding aligns management with shareholders; steady selling can be a warning.")
_e("pledge", "Promoter pledge", "Promoter shares given as collateral for loans.",
   "If the price falls, lenders can sell pledged shares, which pushes the price down further. High or rising pledges are a serious risk.")
_e("governance", "Governance red flags", "Issues that question how the company is run.",
   "Examples: auditor resignations, delayed filings, rising pledges, related-party transactions, regulatory warnings.")
_e("moat", "Competitive advantage (moat)", "What protects the business from competitors.",
   "Brands, network effects, cost advantages, switching costs and licences. It cannot be computed from numbers, so StockMind only uses an explicit analyst rating and leaves it out when none exists.")
_e("industry_outlook", "Industry outlook", "How favourable the industry's growth prospects are.",
   "An analyst judgement about demand, policy support and the competitive structure. It is excluded when not supplied.")
_e("management", "Management quality", "Execution track record and capital allocation.",
   "A qualitative rating. StockMind never guesses it.")
_e("earnings_revision", "Earnings revisions", "Changes in analysts' consensus EPS estimates.",
   "Upward revisions often precede outperformance. Needs a consensus-estimates data feed.")

# ---- technicals
_e("ema", "EMA (Exponential Moving Average)", "An average price that gives more weight to recent days.",
   "Price above a rising EMA suggests an uptrend. EMA 20/50/200 are the common short/medium/long trend gauges; EMA 9/21 are used intraday.",
   "EMA_today = Price x k + EMA_yesterday x (1 - k), with k = 2/(n+1)")
_e("rsi", "RSI (Relative Strength Index)", "A 0-100 momentum gauge.",
   "Compares average gains with average losses over 14 periods (Wilder's method).", "RSI = 100 - 100 / (1 + Avg Gain / Avg Loss)",
   "Above 70 is often called overbought; below 30 oversold; 50-70 is healthy upward momentum.",
   "Strong trends can stay overbought for a long time.")
_e("macd", "MACD", "Trend-following momentum from two EMAs.",
   "MACD = EMA12 - EMA26; signal = EMA9 of MACD; histogram = MACD - signal. A rising histogram means momentum is improving.")
_e("relative_strength", "Relative strength vs NIFTY", "Whether the stock beats the market.",
   "Stock return minus NIFTY 50 return over the same period. Leaders tend to keep leading in the medium term (momentum effect).",
   "RS = Stock return (n days) - Index return (n days)")
_e("breakout", "Breakout", "Price moving above a recent high.",
   "A close above the prior 40-session high on strong volume can mark the start of a new leg up.",
   pitfalls="Many breakouts fail. Volume confirmation and a daily close matter.")
_e("bollinger", "Bollinger band width", "A measure of how tight the price range is.",
   "Low width (a 'squeeze') means volatility is compressed, which often comes before a large move in either direction.")
_e("accumulation", "Accumulation/Distribution line", "Volume-weighted measure of where prices close in their range.",
   "Closes near the high on big volume push the line up (accumulation); closes near the low push it down (distribution).")
_e("delivery", "Delivery percentage", "The share of traded volume that is actually delivered (not squared off intraday).",
   "Rising delivery % with rising volume suggests investors are buying to hold rather than to trade. Exchanges publish delivery data after each session.",
   "Delivery % = Delivered quantity / Traded quantity x 100")
_e("volume", "Volume trend", "Whether trading activity is rising.", "Rising volume confirms price moves; moves on falling volume are less reliable.")
_e("relative_volume", "Relative volume (RVOL)", "Today's volume compared with normal.",
   "RVOL = Today's volume / 20-day average volume. Above 2x means unusual participation.",
   pitfalls="Early in the session, compare against the average volume up to the same time of day.")
_e("vwap", "VWAP (Volume-Weighted Average Price)", "The average price paid today, weighted by volume.",
   "Institutions benchmark execution against VWAP. Price above VWAP means today's average buyer is in profit.",
   "VWAP = sum(Typical Price x Volume) / sum(Volume)")
_e("obi", "Order Book Imbalance (OBI)", "Pending buy quantity versus pending sell quantity.",
   "OBI ranges from -1 (only sellers) to +1 (only buyers). It shows pending intent at a moment in time.",
   "OBI = (Buy Quantity - Sell Quantity) / (Buy Quantity + Sell Quantity)",
   "Above +0.3 means buyers clearly dominate the visible book.",
   "Orders can be cancelled instantly. Large orders that appear and vanish without trading (spoofing) can make OBI misleading. It is not proof of future price gains.",
   "Buy 1,00,000 and sell 40,000: (1,00,000 - 40,000) / 1,40,000 = 0.4286 (42.86%).")
_e("order_quantity", "Order quantity", "The number of SHARES waiting to be bought or sold.",
   "Different from order count: one order of 50,000 shares is a single order with a large quantity.")
_e("order_count", "Order count", "The number of separate ORDERS in the book.",
   "Thousands of tiny orders (high count, small quantity) usually mean retail interest; a few very large orders suggest institutions.")
_e("traded_quantity", "Traded quantity (volume)", "Shares that actually changed hands today.",
   "Unlike pending orders, traded quantity is completed activity.")
_e("traded_value", "Traded value", "Rupee value of shares traded.",
   "Traded value = sum(price x quantity). It compares activity fairly across stocks with different share prices.")
_e("spread", "Bid-ask spread", "The gap between the best buy and sell prices.",
   "A hidden cost: you buy at the ask and sell at the bid. Wide spreads make intraday trading expensive.",
   "Spread (bps) = (Ask - Bid) / Price x 10,000")
_e("opening_range", "Opening range", "The high and low of the first 15 minutes.",
   "A move above the opening-range high that holds above VWAP is a classic intraday breakout setup.")
_e("support_resistance", "Support and resistance", "Price zones where buying or selling has repeatedly appeared.",
   "StockMind finds swing highs and lows and clusters those within 1.5% of each other.")
_e("breadth", "Market breadth", "How many stocks are rising versus falling.",
   "Broad participation makes a rally healthier; an index rising while most stocks fall is fragile.")
_e("atr", "ATR (Average True Range)", "The typical daily price range.",
   "Used to size stop-losses to a stock's own volatility rather than an arbitrary percentage.")
_e("earnings_event", "Earnings event risk", "Results announcements can gap the price.",
   "Swing positions held through results take binary risk in either direction.")
_e("sector_momentum", "Sector momentum", "How the stock's sector is performing.", "Stocks tend to move with their sector.")
_e("liquidity", "Liquidity", "How easily you can buy or sell without moving the price.",
   "Measured here by median daily traded value. Low liquidity means higher slippage and harder exits.")
_e("volatility", "Volatility", "How much the price swings.",
   "Annualised standard deviation of daily returns. Higher volatility means larger potential losses as well as gains.")
_e("drawdown", "Drawdown", "Fall from a previous peak.", "Max drawdown is the largest peak-to-trough fall.")
_e("sector_leadership", "Sector leadership", "Size rank within the sector.",
   "Leaders often have scale advantages; StockMind ranks by market cap within the available universe.")
_e("risk_reward", "Risk/Reward ratio", "Potential reward per rupee risked.",
   "Compares the distance to the target with the distance to the stop-loss.",
   "Risk/Reward = (Target - Entry) / (Entry - Stop-Loss)",
   "2:1 means you aim to make Rs 2 for every Rs 1 risked; you then break even when right about 33% of the time (before costs).")
_e("var", "Value at Risk (historical)", "A bad-case loss estimate from history.",
   "The 95% VaR is the loss exceeded in only 5% of past periods; expected shortfall is the average loss in those worst 5%.",
   pitfalls="History can understate risk in a new crisis.")
_e("auc", "AUC (ROC area)", "How well a model ranks winners above losers.",
   "0.5 = coin flip, 1.0 = perfect. Market models above 0.55 out of sample are rare and fragile.")
_e("brier", "Brier score", "Accuracy of probability estimates.",
   "Mean squared error between predicted probability and outcome (0 = perfect). Compare with the naive score from always predicting the base rate.")
_e("walk_forward", "Walk-forward validation", "Testing a model only on data it has never seen.",
   "Train on the past, test on the next block, roll forward. Purging and an embargo remove training rows whose labels overlap the test period, which prevents data leakage.")
_e("ranking_score", "Ranking score vs probability", "Why a score of 80 is not an 80% chance of profit.",
   "StockMind's 0-100 scores rank stocks by how well their metrics match each horizon's criteria. They are not calibrated probabilities. Only the prediction model outputs a probability, and its out-of-sample accuracy is shown next to it.")


# ---- mutual funds
_e("nav", "NAV (Net Asset Value)", "The per-unit value of a mutual fund, published once a day.",
   "NAV = (market value of the fund's holdings + cash - liabilities) / units outstanding. AMFI publishes NAVs after market hours, so a NAV is always an end-of-day value.",
   "NAV = (Assets - Liabilities) / Units outstanding",
   "Compare NAV changes over time, not NAV levels between funds: a NAV of 20 is not 'cheaper' than a NAV of 200.",
   "A fund that launched recently has a low NAV only because it started at 10.")
_e("expense_ratio", "Expense ratio (TER)", "The yearly fee a fund deducts from its assets.",
   "The total expense ratio is charged daily inside the NAV. Direct plans have lower expense ratios than regular plans because no distributor commission is paid.",
   "Annual cost on Rs 1,00,000 = 1,00,000 x TER",
   "Over long periods small differences compound: 0.5% a year is about 10% of final value over 20 years at 12% returns.")
_e("sharpe", "Sharpe ratio", "Return earned per unit of volatility, above a risk-free rate.",
   "Sharpe = (fund return - risk-free rate) / annualised volatility. StockMind uses the 1-year return and an assumed risk-free rate shown next to the figure.",
   "Sharpe = (R_fund - R_f) / sigma",
   "Higher is better when comparing funds of the same category over the same period.",
   "Not meaningful for very low-volatility funds such as liquid funds, and unstable over short windows.",
   "Return 14%, risk-free 6.5%, volatility 15%: (14 - 6.5) / 15 = 0.50.")
_e("sortino", "Sortino ratio", "Like Sharpe, but only downside volatility counts as risk.",
   "Sortino = (return - risk-free rate) / downside deviation, where downside deviation uses only negative daily returns.",
   "Sortino = (R_fund - R_f) / sigma_downside")
_e("rolling_returns", "Rolling returns", "Every 1-year return the fund has delivered, not just the latest one.",
   "A rolling 1-year return is computed for each day in the history. The spread (minimum, median, maximum, share positive) shows how consistent the fund has been, which a single trailing return hides.",
   read="A high share of positive rolling returns and a narrow range indicate consistency.")
_e("fund_overlap", "Portfolio overlap", "How much two funds hold the same stocks.",
   "Overlap adds up, for every stock both funds hold, the smaller of its two weights. 60% overlap means the two funds are largely the same portfolio.",
   "Overlap = sum over shared stocks of min(weight in A, weight in B)",
   "Owning several funds with high overlap adds cost without adding diversification.")
_e("look_through", "Look-through exposure", "What you actually own once your funds are combined.",
   "Each fund's latest portfolio disclosure is weighted by the amount you hold in it, giving your combined equity / debt split, sector exposure and largest underlying stocks.",
   pitfalls="Portfolio disclosures are monthly and lag by up to a month.")
_e("asset_allocation", "Asset allocation", "The split between equity, debt, cash and other assets.",
   "Equity drives long-term growth and volatility; debt and cash dampen swings. Hybrid funds mix them; their allocation can change over time.")


def get(key: str) -> dict | None:
    return G.get(key)


def all_entries() -> list[dict]:
    return sorted(G.values(), key=lambda e: e["title"])
