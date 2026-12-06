"""Profiles of the FICTIONAL companies used by the sample provider.

Every name below is invented. The profiles are built to exercise the scanners and engines:
compounders, value traps, accumulation, breakouts, distribution, high leverage, pledged
promoters, retail order-count frenzies, spoofing-like order books, and two delisted companies
(kept so that backtests are free of survivorship bias).

Financial amounts are in Rs crore; ``shares_cr`` is shares outstanding in crore (1 crore = 10^7).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Profile:
    symbol: str
    name: str
    sector: str
    industry: str
    tier: str
    pe: float  # target trailing P/E on the final day (sets the final price)
    shares_cr: float
    rev0: float  # FY21 revenue, Rs crore
    rev_cagr: float
    margin0: float  # FY21 EBIT margin
    margin_drift: float = 0.0  # change in EBIT margin per year
    de: float = 0.3  # debt / equity
    vol: float = 0.28  # annualised idiosyncratic volatility
    beta: float = 1.0
    drift: float = 0.10  # annualised idiosyncratic drift before rescaling
    patterns: tuple[str, ...] = ()
    ff: float = 50.0  # free float %
    promoter: float = 50.0
    promoter_trend: float = 0.0  # change per quarter (pp)
    pledge: float = 0.0
    fii: float = 15.0
    fii_trend: float = 0.0
    dii: float = 12.0
    dii_trend: float = 0.0
    payout: float = 0.25
    ocf_conv: float = 1.05  # operating cash flow / net profit
    capex_pct: float = 0.05  # capex / revenue
    recent_shift: float = 0.0  # change to growth in the latest quarters vs history
    turnover: float = 0.002  # daily traded value / market cap
    equity_ratio: float = 0.55  # FY21 equity / revenue
    qual: dict | None = None
    delisted_on: date | None = None
    listing_date: date | None = None
    indices: list[str] = field(default_factory=list)


QUAL_SRC = "Sample analyst input (fictional, for demonstration)"


def _q(moat=None, outlook=None, mgmt=None, flags=(), guidance=None, rev=None) -> dict:
    return {
        "moat_rating": moat,
        "industry_outlook": outlook,
        "management_rating": mgmt,
        "governance_flags": list(flags),
        "guidance_note": guidance,
        "earnings_revision_pct": rev,
        "source": QUAL_SRC,
    }


PROFILES: list[Profile] = [
    # ---------------- large caps (sample NIFTY 50) ----------------
    Profile("ARVEX", "Arvexa Softech", "Information Technology", "IT Services", "large", pe=27,
            shares_cr=360, rev0=62000, rev_cagr=0.11, margin0=0.24, margin_drift=0.002, de=0.02,
            vol=0.20, beta=0.85, payout=0.6, ocf_conv=1.1, capex_pct=0.03, ff=28, promoter=72,
            fii=12, dii=9, turnover=0.0015, qual=_q(8, 6, 8, guidance="Guided 8-10% constant-currency growth", rev=1.5)),
    Profile("ORIBK", "Orinova Bank", "Banking", "Private Bank", "large", pe=19, shares_cr=760,
            rev0=120000, rev_cagr=0.16, margin0=0.30, margin_drift=0.004, de=6.5, vol=0.22, beta=1.1,
            payout=0.15, ocf_conv=1.0, capex_pct=0.01, ff=100, promoter=0, fii=48, dii=30,
            turnover=0.0025, equity_ratio=1.4, qual=_q(7, 7, 8, rev=2.0)),
    Profile("KESFM", "Kesvara Consumer", "FMCG", "Personal Care", "large", pe=56, shares_cr=235,
            rev0=48000, rev_cagr=0.09, margin0=0.21, margin_drift=0.001, de=0.0, vol=0.17, beta=0.6,
            payout=0.85, ocf_conv=1.15, capex_pct=0.025, ff=38, promoter=62, fii=15, dii=11,
            turnover=0.001, qual=_q(9, 6, 8, rev=-0.5)),
    Profile("VYNPH", "Vynora Lifesciences", "Pharma", "Formulations", "large", pe=33, shares_cr=240,
            rev0=38000, rev_cagr=0.12, margin0=0.19, margin_drift=0.006, de=0.08, vol=0.22, beta=0.7,
            payout=0.3, capex_pct=0.06, ff=46, promoter=54, fii=18, dii=14, qual=_q(7, 7, 7, rev=3.0)),
    Profile("TRAPW", "Tralvik Power", "Energy", "Power Generation", "large", pe=17, shares_cr=970,
            rev0=110000, rev_cagr=0.08, margin0=0.18, de=1.3, vol=0.24, beta=1.0, payout=0.4,
            ocf_conv=1.3, capex_pct=0.12, ff=49, promoter=51, fii=17, dii=20, qual=_q(6, 6, 6)),
    Profile("MORST", "Morvane Steel", "Metals", "Steel", "large", pe=11, shares_cr=1220,
            rev0=160000, rev_cagr=0.06, margin0=0.15, margin_drift=-0.008, de=1.1, vol=0.33, beta=1.4,
            payout=0.2, ocf_conv=1.2, capex_pct=0.08, ff=55, promoter=45, fii=20, dii=18,
            patterns=("distribution",), recent_shift=-0.10, qual=_q(4, 4, 6, rev=-6.0)),
    Profile("ZEMAU", "Zemora Motors", "Automobile", "Passenger Vehicles", "large", pe=24, shares_cr=310,
            rev0=82000, rev_cagr=0.13, margin0=0.09, margin_drift=0.004, de=0.15, vol=0.27, beta=1.15,
            payout=0.3, capex_pct=0.05, ff=50, promoter=50, fii=21, dii=16, qual=_q(6, 7, 7, rev=1.0)),
    Profile("HELTL", "Helvari Telecom", "Telecom", "Telecom Services", "large", pe=62, shares_cr=590,
            rev0=95000, rev_cagr=0.12, margin0=0.16, margin_drift=0.012, de=2.4, vol=0.25, beta=0.9,
            payout=0.05, ocf_conv=1.8, capex_pct=0.22, ff=45, promoter=55, fii=24, dii=14,
            qual=_q(7, 6, 6, flags=("High leverage",))),
    Profile("QUAFN", "Quarvel Finance", "Financial Services", "NBFC", "large", pe=31, shares_cr=62,
            rev0=26000, rev_cagr=0.24, margin0=0.36, de=3.5, vol=0.30, beta=1.3, payout=0.12,
            ocf_conv=0.9, capex_pct=0.01, ff=44, promoter=56, fii=20, dii=12, equity_ratio=1.6,
            qual=_q(7, 8, 8, rev=2.5)),
    Profile("DRAIN", "Dravik Infra Projects", "Capital Goods", "Engineering & Construction", "large",
            pe=34, shares_cr=140, rev0=130000, rev_cagr=0.12, margin0=0.10, margin_drift=0.002, de=0.6,
            vol=0.24, beta=1.1, payout=0.25, ocf_conv=0.8, capex_pct=0.02, ff=100, promoter=0, fii=22,
            dii=38, qual=_q(7, 8, 7, guidance="Order book 3.5x revenue", rev=1.2)),
    Profile("PELCH", "Pelvora Coatings", "Chemicals", "Paints", "large", pe=58, shares_cr=96,
            rev0=22000, rev_cagr=0.11, margin0=0.19, margin_drift=-0.006, de=0.05, vol=0.22, beta=0.7,
            payout=0.55, capex_pct=0.05, ff=47, promoter=53, fii=16, dii=10, recent_shift=-0.06,
            qual=_q(8, 5, 8, rev=-3.5)),
    Profile("SAVBK", "Savrin Bank", "Banking", "Public Sector Bank", "large", pe=9, shares_cr=890,
            rev0=280000, rev_cagr=0.09, margin0=0.10, margin_drift=0.01, de=12.0, vol=0.27, beta=1.25,
            payout=0.2, ocf_conv=1.0, capex_pct=0.005, ff=43, promoter=57, fii=11, dii=24,
            equity_ratio=1.0, qual=_q(5, 6, 5)),
    # ---------------- sample NIFTY NEXT 50 ----------------
    Profile("NIVEL", "Nivelta Electricals", "Capital Goods", "Electrical Equipment", "large", pe=48,
            shares_cr=64, rev0=9000, rev_cagr=0.27, margin0=0.11, margin_drift=0.009, de=0.05, vol=0.30,
            beta=1.2, drift=0.25, payout=0.15, capex_pct=0.06, ff=42, promoter=58, fii=14, fii_trend=0.5,
            dii=13, dii_trend=0.4, turnover=0.004, qual=_q(7, 9, 8, guidance="Capacity doubling by FY28", rev=5.0)),
    Profile("CORSC", "Corvanta Specialty Chem", "Chemicals", "Specialty Chemicals", "mid", pe=15,
            shares_cr=38, rev0=7500, rev_cagr=0.15, margin0=0.17, margin_drift=0.003, de=0.12, vol=0.29,
            payout=0.2, capex_pct=0.07, ff=40, promoter=60, fii=8, fii_trend=0.3, dii=12, dii_trend=0.3,
            patterns=("value",), qual=_q(6, 7, 7, rev=2.0)),
    Profile("SOLRN", "Solvane Renewables", "Renewable Energy", "Solar Power", "large", pe=95,
            shares_cr=160, rev0=4200, rev_cagr=0.38, margin0=0.30, margin_drift=0.004, de=3.1, vol=0.45,
            beta=1.5, drift=0.15, payout=0.0, ocf_conv=0.7, capex_pct=0.6, ff=36, promoter=64, pledge=8,
            fii=14, dii=5, turnover=0.006, qual=_q(5, 9, 6, flags=("Promoter pledge", "High leverage"))),
    Profile("KADEF", "Kadrix Defence Systems", "Defence", "Defence Electronics", "mid", pe=36,
            shares_cr=73, rev0=6200, rev_cagr=0.21, margin0=0.18, margin_drift=0.005, de=0.0, vol=0.30,
            beta=1.0, drift=0.2, payout=0.3, capex_pct=0.05, ff=49, promoter=51, fii=9, fii_trend=0.6,
            dii=18, dii_trend=0.5, patterns=("accumulation",), turnover=0.004,
            qual=_q(8, 9, 7, guidance="Order inflow guidance raised", rev=4.0)),
    Profile("PALHS", "Palvista Hospitals", "Healthcare", "Hospitals", "large", pe=52, shares_cr=140,
            rev0=11000, rev_cagr=0.22, margin0=0.14, margin_drift=0.006, de=0.35, vol=0.24, beta=0.8,
            drift=0.18, payout=0.1, capex_pct=0.15, ff=70, promoter=30, fii=38, fii_trend=0.3, dii=18,
            qual=_q(8, 8, 8, rev=1.5)),
    Profile("MEHFN", "Mehrova Housing Finance", "Financial Services", "Housing Finance", "mid", pe=13,
            shares_cr=55, rev0=9800, rev_cagr=0.17, margin0=0.32, margin_drift=0.002, de=5.5, vol=0.31,
            beta=1.3, payout=0.15, ocf_conv=0.9, capex_pct=0.01, ff=65, promoter=35, fii=26, dii=19,
            equity_ratio=1.5, qual=_q(5, 7, 6)),
    Profile("SUNFD", "Sunvari Foods", "FMCG", "Packaged Foods", "mid", pe=44, shares_cr=48,
            rev0=6500, rev_cagr=0.14, margin0=0.12, margin_drift=0.004, de=0.1, vol=0.22, beta=0.6,
            payout=0.35, capex_pct=0.05, ff=40, promoter=60, fii=11, dii=13),
    Profile("ANDLG", "Androva Logistics", "Infrastructure", "Logistics", "mid", pe=29, shares_cr=58,
            rev0=5200, rev_cagr=0.19, margin0=0.13, margin_drift=0.004, de=0.4, vol=0.28, beta=1.1,
            drift=0.15, payout=0.2, capex_pct=0.1, ff=45, promoter=55, fii=12, fii_trend=0.25, dii=15,
            patterns=("breakout",), turnover=0.004, qual=_q(6, 8, 7, rev=2.5)),
    # ---------------- mid caps ----------------
    Profile("TAPEN", "Tapriva Precision Engg", "Capital Goods", "Industrial Machinery", "mid", pe=33,
            shares_cr=21, rev0=1800, rev_cagr=0.29, margin0=0.13, margin_drift=0.012, de=0.15, vol=0.34,
            beta=1.2, drift=0.25, payout=0.1, capex_pct=0.08, ff=38, promoter=62, fii=6, fii_trend=0.5,
            dii=10, dii_trend=0.6, turnover=0.004, qual=_q(7, 9, 8, guidance="Export orders scaling", rev=6.0)),
    Profile("LONDP", "Lonvex Digital", "Information Technology", "Internet Platforms", "mid", pe=70,
            shares_cr=30, rev0=1500, rev_cagr=0.31, margin0=-0.08, margin_drift=0.05, de=0.0, vol=0.42,
            beta=1.4, drift=0.1, payout=0.0, ocf_conv=1.4, capex_pct=0.04, ff=80, promoter=20, fii=35,
            dii=14, patterns=("turnaround",), turnover=0.006, qual=_q(6, 8, 6)),
    Profile("KOSAG", "Kosvira Agrochem", "Chemicals", "Agrochemicals", "mid", pe=21, shares_cr=40,
            rev0=4800, rev_cagr=0.07, margin0=0.14, margin_drift=-0.012, de=0.9, vol=0.33, beta=1.0,
            drift=-0.05, payout=0.1, ocf_conv=0.5, capex_pct=0.06, ff=48, promoter=52, promoter_trend=-0.6,
            pledge=24, fii=7, fii_trend=-0.4, dii=9, dii_trend=-0.3, recent_shift=-0.12,
            patterns=("downtrend",), qual=_q(4, 5, 3, flags=("Promoter pledge rising", "Auditor resignation FY26"), rev=-9.0)),
    Profile("BETAC", "Betrova Auto Components", "Automobile", "Auto Components", "mid", pe=22,
            shares_cr=33, rev0=3600, rev_cagr=0.17, margin0=0.11, margin_drift=0.005, de=0.25, vol=0.30,
            beta=1.1, payout=0.2, capex_pct=0.06, ff=45, promoter=55, fii=7, fii_trend=0.4, dii=11,
            dii_trend=0.5, patterns=("accumulation",), turnover=0.003, qual=_q(6, 7, 7, rev=3.0)),
    Profile("CHIAQ", "Chilvane Aquafoods", "FMCG", "Seafood Processing", "small", pe=9, shares_cr=18,
            rev0=2400, rev_cagr=0.13, margin0=0.10, margin_drift=0.003, de=0.3, vol=0.33, beta=0.9,
            payout=0.15, capex_pct=0.04, ff=48, promoter=52, fii=3, fii_trend=0.2, dii=4, dii_trend=0.2,
            patterns=("value",), qual=_q(4, 6, 6)),
    Profile("SABDG", "Sabriva Diagnostics", "Healthcare", "Diagnostics", "mid", pe=38, shares_cr=12,
            rev0=1300, rev_cagr=0.16, margin0=0.22, margin_drift=0.0, de=0.0, vol=0.27, beta=0.7,
            payout=0.4, capex_pct=0.06, ff=55, promoter=45, fii=19, dii=17),
    Profile("PENCM", "Penvora Cement", "Construction Materials", "Cement", "mid", pe=26, shares_cr=28,
            rev0=5400, rev_cagr=0.10, margin0=0.15, margin_drift=0.002, de=0.5, vol=0.27, beta=1.0,
            payout=0.2, ocf_conv=1.2, capex_pct=0.1, ff=42, promoter=58, fii=10, dii=14, qual=_q(6, 6, 6)),
    Profile("RUBTX", "Rubvella Textiles", "Textiles", "Apparel", "small", pe=14, shares_cr=22,
            rev0=2900, rev_cagr=0.06, margin0=0.08, margin_drift=-0.003, de=0.8, vol=0.32, beta=0.9,
            payout=0.1, ocf_conv=0.7, capex_pct=0.05, ff=42, promoter=58, pledge=5, fii=2, dii=4),
    # ---------------- small / micro caps ----------------
    Profile("ZIPEV", "Zipvolt EV Systems", "Automobile", "EV Components", "small", pe=88, shares_cr=9,
            rev0=180, rev_cagr=0.48, margin0=0.04, margin_drift=0.018, de=0.6, vol=0.55, beta=1.5,
            drift=0.3, payout=0.0, ocf_conv=0.4, capex_pct=0.18, ff=35, promoter=65, fii=3, fii_trend=0.3,
            dii=2, turnover=0.012, qual=_q(5, 9, 6, flags=("Limited operating history",))),
    Profile("MICRL", "Microlyne Semicon", "Capital Goods", "Electronics Manufacturing", "small",
            pe=41, shares_cr=8, rev0=420, rev_cagr=0.36, margin0=0.10, margin_drift=0.01, de=0.2, vol=0.45,
            beta=1.3, drift=0.3, payout=0.0, capex_pct=0.12, ff=40, promoter=60, fii=4, fii_trend=0.4,
            dii=5, dii_trend=0.5, turnover=0.008, qual=_q(6, 9, 7, rev=7.0)),
    Profile("TINDL", "Tindora Realty", "Realty", "Residential Real Estate", "small", pe=18, shares_cr=15,
            rev0=900, rev_cagr=0.04, margin0=0.16, margin_drift=-0.01, de=2.2, vol=0.48, beta=1.6,
            drift=-0.15, payout=0.0, ocf_conv=0.2, capex_pct=0.03, ff=35, promoter=65, promoter_trend=-0.5,
            pledge=48, fii=2, fii_trend=-0.2, dii=1, patterns=("distribution",), recent_shift=-0.08,
            qual=_q(3, 5, 2, flags=("Promoter pledge 48%", "Delayed filings"))),
    Profile("OMBRA", "Ombrava Pharma", "Pharma", "Generics", "small", pe=6, shares_cr=11, rev0=1100,
            rev_cagr=0.03, margin0=0.12, margin_drift=-0.004, de=0.7, vol=0.38, beta=0.8, drift=-0.05,
            payout=0.0, ocf_conv=0.25, capex_pct=0.03, ff=45, promoter=55, fii=1, dii=2,
            patterns=("value_trap",), qual=_q(3, 5, 4, flags=("USFDA warning letter",))),
    Profile("FLXPK", "Flexora Packaging", "Chemicals", "Packaging", "micro", pe=31, shares_cr=6,
            rev0=140, rev_cagr=0.05, margin0=0.07, de=0.9, vol=0.6, beta=1.2, payout=0.0, ocf_conv=0.6,
            capex_pct=0.05, ff=30, promoter=70, fii=0.2, dii=0.1, patterns=("retail_frenzy",),
            turnover=0.03),
    Profile("GRNAG", "Greniva Agritech", "Chemicals", "Fertilisers", "micro", pe=24, shares_cr=5,
            rev0=260, rev_cagr=0.08, margin0=0.09, de=0.5, vol=0.5, beta=1.0, payout=0.0, ocf_conv=0.7,
            capex_pct=0.05, ff=38, promoter=62, fii=0.5, dii=0.4, patterns=("spoof",), turnover=0.015),
    Profile("VAYUD", "Vayudra Drones", "Defence", "Drones & Aerospace", "small", pe=64, shares_cr=4,
            rev0=110, rev_cagr=0.52, margin0=0.12, margin_drift=0.01, de=0.1, vol=0.55, beta=1.3,
            drift=0.35, payout=0.0, ocf_conv=0.6, capex_pct=0.1, ff=42, promoter=58, fii=2, fii_trend=0.3,
            dii=3, dii_trend=0.3, patterns=("breakout",), turnover=0.01, listing_date=date(2024, 3, 18),
            qual=_q(5, 9, 6, flags=("Recently listed",))),
    Profile("CRSTL", "Crestal Water Tech", "Infrastructure", "Water Treatment", "small", pe=27,
            shares_cr=7, rev0=520, rev_cagr=0.26, margin0=0.12, margin_drift=0.008, de=0.1, vol=0.36,
            beta=1.0, drift=0.25, payout=0.1, capex_pct=0.06, ff=45, promoter=55, fii=3, fii_trend=0.35,
            dii=6, dii_trend=0.45, turnover=0.006, qual=_q(7, 9, 8, guidance="Municipal order pipeline growing", rev=4.5)),
    # ---------------- delisted (history only) ----------------
    Profile("DELTX", "Deltrix Textiles", "Textiles", "Yarn", "small", pe=8, shares_cr=10, rev0=800,
            rev_cagr=-0.05, margin0=0.06, margin_drift=-0.02, de=2.5, vol=0.5, beta=1.1, drift=-0.6,
            payout=0.0, ocf_conv=0.2, ff=40, promoter=60, pledge=60, delisted_on=date(2025, 6, 13)),
    Profile("OLDFN", "Oldvane Finance", "Financial Services", "NBFC", "small", pe=10, shares_cr=12,
            rev0=900, rev_cagr=0.02, margin0=0.25, de=4.0, vol=0.4, beta=1.2, drift=-0.3, payout=0.0,
            ocf_conv=0.6, ff=45, promoter=55, equity_ratio=1.2, delisted_on=date(2025, 11, 7)),
]

NIFTY50 = ["ARVEX", "ORIBK", "KESFM", "VYNPH", "TRAPW", "MORST", "ZEMAU", "HELTL", "QUAFN", "DRAIN", "PELCH", "SAVBK"]
NEXT50 = ["NIVEL", "SOLRN", "PALHS", "CORSC", "KADEF", "MEHFN", "SUNFD", "ANDLG"]
SENSEX = ["ARVEX", "ORIBK", "KESFM", "VYNPH", "TRAPW", "ZEMAU", "HELTL", "QUAFN", "DRAIN", "SAVBK"]
BANK_INDEX = ["ORIBK", "SAVBK", "QUAFN"]
MIDCAP = ["CORSC", "KADEF", "MEHFN", "SUNFD", "ANDLG", "TAPEN", "LONDP", "KOSAG", "BETAC", "SABDG", "PENCM"]
SMALLCAP = ["CHIAQ", "RUBTX", "ZIPEV", "MICRL", "TINDL", "OMBRA", "VAYUD", "CRSTL"]


def index_membership(symbol: str) -> list[str]:
    out: list[str] = []
    if symbol in NIFTY50:
        out += ["NIFTY 50", "NIFTY 100", "NIFTY 200", "NIFTY 500"]
    if symbol in NEXT50:
        out += ["NIFTY NEXT 50", "NIFTY 100", "NIFTY 200", "NIFTY 500"]
    if symbol in SENSEX:
        out.append("SENSEX")
    if symbol in BANK_INDEX:
        out.append("BANK NIFTY")
    if symbol in MIDCAP:
        out += ["NIFTY MIDCAP 150", "NIFTY 200", "NIFTY 500"]
    if symbol in SMALLCAP:
        out += ["NIFTY SMALLCAP 250", "NIFTY 500"]
    return sorted(set(out))
