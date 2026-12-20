"""Category-specific fund scoring: separate models for equity, hybrid, debt and passive funds, normalised WITHIN the peer group.

* Research rank is not suitability: eligibility.py decides whether a ranked fund fits the investor.
* Each model is a set of themes with weights; a theme is the mean percentile of its available metrics.
* Missing data: themes without any metric are dropped and weights renormalised; coverage = share of model weight that had data.
  Funds under MIN_COVERAGE get no score ("Insufficient data") instead of a misleading one.
* The equity weights follow the roadmap's illustrative example (25/20/20/15/10/10). All weights are hypotheses to validate.
Yield to maturity is shown for debt funds but NOT scored: it is not a promised return and would reward credit risk.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import category_metrics as cm
from . import fund_analytics as fa
from . import scorecard as sc

MIN_COVERAGE = 0.60
GROUPS = ("equity", "hybrid", "debt", "passive", "other")

# metric -> direction (+1 higher is better, -1 lower is better); scorecard.METRICS supplies the rest.
EXTRA_DIRECTION = {"information_ratio": +1, "sortino": +1, "downside_dev": -1, "alpha": +1, "tracking_diff_abs": -1, "tracking_error": -1, "aum_cr": +1}
LABELS = {"information_ratio": "Information ratio", **{k: v[2] for k, v in sc.METRICS.items()}, "sortino": "Sortino ratio", "downside_dev": "Downside deviation", "alpha": "Alpha vs benchmark",
          "tracking_diff_abs": "Tracking difference (absolute)", "tracking_error": "Tracking error", "aum_cr": "AUM (Rs crore)"}


def direction(metric: str) -> int:
    return EXTRA_DIRECTION[metric] if metric in EXTRA_DIRECTION else sc.METRICS[metric][1]


# theme -> (weight, [metrics])
EQUITY = {"Rolling-return consistency": (0.25, ["median_roll3y", "pct_3y_below_inflation"]),
          "Risk-adjusted performance": (0.20, ["sharpe", "sortino"]),
          "Downside protection": (0.20, ["max_drawdown", "downside_dev", "longest_underwater_years"]),
          "Benchmark-relative performance": (0.15, ["alpha", "pct_1y_lagging", "information_ratio"]),
          "Cost": (0.10, ["expense_ratio"]),
          "Diversification": (0.10, ["top10_concentration"])}
HYBRID = {"Rolling-return consistency": (0.25, ["median_roll3y", "pct_3y_below_inflation"]),
          "Risk-adjusted performance": (0.20, ["sharpe", "sortino"]),
          "Downside protection": (0.25, ["max_drawdown", "downside_dev", "longest_underwater_years"]),
          "Benchmark-relative performance": (0.10, ["alpha", "pct_1y_lagging", "information_ratio"]),
          "Cost": (0.10, ["expense_ratio"]), "Diversification": (0.10, ["top10_concentration"])}
DEBT = {"Stability (drawdown, volatility)": (0.30, ["max_drawdown", "volatility", "longest_underwater_years"]),
        "Credit quality": (0.25, ["aaa_share"]), "Cost": (0.20, ["expense_ratio"]),
        "Return consistency": (0.15, ["median_roll3y", "pct_3y_below_inflation"]), "Interest-rate sensitivity (lower duration)": (0.10, ["mod_duration"])}
PASSIVE = {"Tracking difference": (0.30, ["tracking_diff_abs"]), "Tracking error": (0.30, ["tracking_error"]),
           "Cost": (0.30, ["expense_ratio"]), "Size / liquidity": (0.10, ["aum_cr"])}
MODELS = {"equity": EQUITY, "hybrid": HYBRID, "debt": DEBT, "passive": PASSIVE, "other": PASSIVE}

_DEBT = ("liquid", "overnight", "money market", "ultra short", "low duration", "short duration", "corporate bond", "gilt", "credit risk",
         "banking & psu", "banking and psu", "dynamic bond", "floater", "debt", "bond")
_HYB = ("hybrid", "balanced", "equity savings", "arbitrage", "multi asset", "dynamic asset")
_PASSIVE = ("index", "etf", "nifty", "sensex")
_OTHER = ("gold", "silver", "international", "global", "us equity", "nasdaq", "overseas", "fund of fund")


def group_of(category_text: str) -> str:
    """Peer group from a category label (AMFI category or scheme name). Order matters: other, hybrid, debt, passive, else equity."""
    c = (category_text or "").lower()
    for words, group in ((_OTHER, "other"), (_HYB, "hybrid"), (_DEBT, "debt"), (_PASSIVE, "passive")):
        if any(k in c for k in words):
            return group
    return "equity"


def extended_table(navs: dict[str, pd.Series], factsheet: pd.DataFrame | None = None, benchmark: pd.Series | None = None,
                   inflation: float = 0.06, rf: float = fa.DEFAULT_RF) -> pd.DataFrame:
    """scorecard.build_table plus Sortino, downside deviation, alpha and tracking metrics."""
    t = sc.build_table(navs, factsheet, benchmark, inflation, rf)
    extra = {}
    for name, s in navs.items():
        a, _ = cm.alpha_beta(s, benchmark, rf) if benchmark is not None else (float("nan"), float("nan"))
        extra[name] = {"information_ratio": cm.information_ratio(s, benchmark) if benchmark is not None else float("nan"),
                       "sortino": cm.sortino(s, rf), "downside_dev": cm.downside_deviation(s, rf), "alpha": a,
                       "tracking_diff_abs": abs(cm.tracking_difference(s, benchmark)) if benchmark is not None else float("nan"),
                       "tracking_error": cm.tracking_error(s, benchmark) if benchmark is not None else float("nan")}
    e = pd.DataFrame.from_dict(extra, orient="index")
    for c in e.columns:
        t[c] = e[c]
    if "aum_cr" not in t.columns:
        t["aum_cr"] = np.nan
    return t


def score_group(table: pd.DataFrame, group: str, weights: dict[str, float] | None = None) -> pd.DataFrame:
    """Score the funds in `table` (one peer group) with that group's model. Returns theme scores, Overall score, Data coverage, Rank."""
    model = MODELS[group]
    if len(table) < 2:
        raise ValueError("Compare at least two funds of the same group to score them.")
    pct = {}
    for theme, (w, metrics) in model.items():
        cols = [sc.percentile_scores(table[m], direction(m)) for m in metrics if m in table.columns]
        pct[theme] = pd.concat(cols, axis=1).mean(axis=1, skipna=True) if cols else pd.Series(np.nan, index=table.index)
    out = pd.DataFrame(pct)
    w = pd.Series({t: (weights or {}).get(t, model[t][0]) for t in model})
    if (w < 0).any() or w.sum() <= 0:
        raise ValueError("Weights must be non-negative and not all zero.")
    have = out.notna()
    wsum = (have * w).sum(axis=1)
    out["Overall score"] = (out.fillna(0) * w).sum(axis=1) / wsum.replace(0, np.nan)
    out["Data coverage"] = wsum / w.sum()
    out.loc[out["Data coverage"] < MIN_COVERAGE, "Overall score"] = np.nan
    out["Rank"] = out["Overall score"].rank(ascending=False, method="min")
    return out.sort_values("Rank", na_position="last")


def score_all(table: pd.DataFrame, groups: pd.Series, weights: dict[str, dict[str, float]] | None = None) -> dict[str, pd.DataFrame]:
    """Score every peer group that has two or more funds. Returns {group: score table}."""
    res = {}
    for g in GROUPS:
        members = groups[groups == g].index
        if len(members) >= 2:
            res[g] = score_group(table.loc[members], g, (weights or {}).get(g))
    return res
