"""Transparent weighted scoring.

A score is a weighted average of components. Each component is the average of its metric
sub-scores (0-100). A metric with missing data is excluded rather than set to zero, and the
weights of the remaining components are renormalised. ``coverage`` reports how much of the
intended weight had data, and it drives the confidence label and the uncertainty band.

These are RANKING scores. They are not calibrated probabilities of profit.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field

RANKING_DISCLAIMER = (
    "This is a relative ranking score (0-100) built from the metrics shown. "
    "It is not a probability of profit and it is not a buy or sell instruction."
)


def scale(value: float | None, bad: float, good: float) -> float | None:
    """Map ``value`` linearly so that ``bad`` -> 0 and ``good`` -> 100 (clamped).
    Works in both directions (``bad`` may be greater than ``good``)."""
    if value is None:
        return None
    if good == bad:
        return 50.0
    t = (value - bad) / (good - bad)
    return max(0.0, min(100.0, t * 100.0))


def band(value: float | None, ideal_lo: float, ideal_hi: float, width: float) -> float | None:
    """100 inside [ideal_lo, ideal_hi], falling linearly to 0 at ``width`` outside it."""
    if value is None:
        return None
    if ideal_lo <= value <= ideal_hi:
        return 100.0
    d = ideal_lo - value if value < ideal_lo else value - ideal_hi
    return max(0.0, 100.0 - d / width * 100.0)


@dataclass
class Metric:
    key: str
    label: str
    value: float | str | None
    display: str
    score: float | None
    explanation: str
    learn_key: str | None = None


@dataclass
class Component:
    key: str
    name: str
    weight: float
    metrics: list[Metric] = field(default_factory=list)
    note: str | None = None

    @property
    def score(self) -> float | None:
        vals = [m.score for m in self.metrics if m.score is not None]
        return sum(vals) / len(vals) if vals else None

    @property
    def missing(self) -> list[str]:
        return [m.label for m in self.metrics if m.score is None]


@dataclass
class ScoreResult:
    horizon: str
    score: float | None
    coverage: float
    confidence: str
    confidence_value: float
    uncertainty: float
    components: list[Component]
    calculation: str
    strengths: list[str]
    weaknesses: list[str]
    missing: list[str]
    disclaimer: str = RANKING_DISCLAIMER

    def to_dict(self) -> dict:
        d = asdict(self)
        for c, cd in zip(self.components, d["components"]):
            cd["score"] = None if c.score is None else round(c.score, 1)
            cd["missing"] = c.missing
        if self.score is not None:
            d["score"] = round(self.score, 1)
        return d


def fmt(v: float | None, suffix: str = "", decimals: int = 1, prefix: str = "") -> str:
    if v is None:
        return "Not available"
    return f"{prefix}{v:,.{decimals}f}{suffix}"


def combine(horizon: str, components: list[Component], quality: float = 1.0) -> ScoreResult:
    total_w = sum(c.weight for c in components)
    avail = [c for c in components if c.score is not None]
    avail_w = sum(c.weight for c in avail)
    coverage = avail_w / total_w if total_w else 0.0
    # metric-level coverage inside available components also matters
    n_metrics = sum(len(c.metrics) for c in components)
    n_have = sum(1 for c in components for m in c.metrics if m.score is not None)
    metric_cov = n_have / n_metrics if n_metrics else 0.0
    score = sum(c.weight * c.score for c in avail) / avail_w if avail_w else None
    conf_val = max(0.0, min(1.0, (0.6 * coverage + 0.4 * metric_cov) * quality))
    conf = "high" if conf_val >= 0.8 else "medium" if conf_val >= 0.6 else "low"
    uncertainty = round(5 + 25 * (1 - conf_val), 1)
    parts = [f"{c.weight:g}% x {c.score:.0f}" for c in avail]
    calc = (
        f"Score = sum(weight x component score) / sum(available weights) = ({' + '.join(parts)}) / {avail_w:g} = {score:.1f}"
        if score is not None else "Not enough data to compute a score."
    )
    if avail_w < total_w:
        calc += f". {total_w - avail_w:g}% of weight had no data and was excluded."
    strengths, weaknesses = [], []
    for c in sorted(avail, key=lambda c: c.weight * abs(c.score - 50), reverse=True):
        best = max((m for m in c.metrics if m.score is not None), key=lambda m: m.score)
        worst = min((m for m in c.metrics if m.score is not None), key=lambda m: m.score)
        if c.score >= 70:
            strengths.append(f"{c.name}: {best.explanation}")
        elif c.score <= 35:
            weaknesses.append(f"{c.name}: {worst.explanation}")
    missing = [f"{c.name} / {m}" for c in components for m in c.missing]
    return ScoreResult(horizon, score, round(coverage, 3), conf, round(conf_val, 3), uncertainty,
                       components, calc, strengths, weaknesses, missing)


def metric(key: str, label: str, value, scorer: Callable[[float], float | None], explain_good: str,
           explain_bad: str, display: str | None = None, learn_key: str | None = None,
           missing_reason: str | None = None) -> Metric:
    """Build a metric. ``explain_good`` / ``explain_bad`` are format strings with ``{v}``."""
    if value is None:
        return Metric(key, label, None, "Not available", None, missing_reason or "Data not available.", learn_key or key)
    sc = scorer(value)
    disp = display if display is not None else (f"{value:,.2f}" if isinstance(value, float) else str(value))
    text = (explain_good if (sc is not None and sc >= 50) else explain_bad).format(v=value)
    return Metric(key, label, value, disp, None if sc is None else round(sc, 1), text, learn_key or key)
