"""Indian equity delivery transaction costs, slippage and capital-gains tax.

Rates are configurable defaults that approximate charges for NSE delivery trades. Verify them
against your broker's current contract note and the latest notifications before relying on them.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class CostModel:
    brokerage_pct: float = 0.0003  # 0.03% per order ...
    brokerage_cap: float = 20.0  # ... capped at Rs 20 per order
    stt_pct: float = 0.001  # Securities Transaction Tax, delivery: 0.1% on buy and on sell
    exchange_txn_pct: float = 0.0000297  # NSE transaction charge
    sebi_fee_pct: float = 0.000001  # Rs 10 per crore
    stamp_duty_buy_pct: float = 0.00015  # 0.015% on the buy side
    gst_pct: float = 0.18  # on brokerage + exchange + SEBI fees
    base_slippage_bps: float = 5.0
    impact_bps_per_pct_adv: float = 10.0  # extra slippage per 1% of average daily traded value
    max_participation: float = 0.05  # liquidity constraint: max order size as a share of ADV
    stcg_rate: float = 0.20  # short-term capital gains tax (holding < 12 months)

    def order_cost(self, value: float, side: str, adv_value: float | None) -> dict:
        brokerage = min(value * self.brokerage_pct, self.brokerage_cap)
        stt = value * self.stt_pct
        exch = value * self.exchange_txn_pct
        sebi = value * self.sebi_fee_pct
        stamp = value * self.stamp_duty_buy_pct if side == "buy" else 0.0
        gst = (brokerage + exch + sebi) * self.gst_pct
        part = (value / adv_value) if adv_value else 0.0
        slip_bps = self.base_slippage_bps + self.impact_bps_per_pct_adv * part * 100
        slippage = value * slip_bps / 1e4
        total = brokerage + stt + exch + sebi + stamp + gst + slippage
        return {"brokerage": brokerage, "stt": stt, "exchange": exch, "sebi": sebi, "stamp": stamp, "gst": gst,
                "slippage": slippage, "total": total, "slippage_bps": slip_bps}

    def describe(self) -> dict:
        d = asdict(self)
        d["note"] = ("Approximate NSE delivery charges. Brokerage varies by broker; statutory rates change "
                     "over time. Taxes are a simplified annual STCG estimate on net realised gains.")
        return d
