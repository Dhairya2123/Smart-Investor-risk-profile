"""Eligibility and investor fit, kept separate from the research rank.

  Research eligibility : enough history, no unresolved data errors (a fund failing this is not scored).
  Investor fit         : category and horizon fit the investor's allocation (a fund can rank well and still not fit).
Every fund gets a written reason either way. Thresholds are illustrative and meant to be validated.
"""
from __future__ import annotations

import pandas as pd

from .allocation import Allocation
from .data_quality import Issue

MIN_HISTORY_YEARS = 3.0
EQUITY_MIN_HORIZON = 5.0
HIGH_RISK_EQUITY_MIN_HORIZON = 7.0
HYBRID_MIN_HORIZON = 3.0
MIN_AAA_CONSERVATIVE = 0.50
SATELLITE_MAX = 0.10
HIGH_RISK_WORDS = ("small cap", "smallcap", "mid cap", "midcap", "sectoral", "thematic")


def evaluate(table: pd.DataFrame, groups: pd.Series, issues: list[Issue], alloc: Allocation, horizon_years: float,
             profile_index: int, names: dict[str, str] | None = None) -> pd.DataFrame:
    """One row per fund: Group, Research-eligible, Fits investor, Reason. profile_index 0 = most conservative."""
    by_series: dict[str, list[Issue]] = {}
    for i in issues:
        by_series.setdefault(i.series, []).append(i)
    rows = []
    for fund in table.index:
        g = groups.get(fund, "equity")
        errs = [i.message for i in by_series.get(fund, []) if i.severity == "error"]
        hist = table.loc[fund].get("history_years")
        elig, why = True, []
        if pd.notna(hist) and hist < MIN_HISTORY_YEARS:
            elig = False
            why.append(f"only {hist:.1f} years of history (needs {MIN_HISTORY_YEARS:.0f}+ for rolling metrics)")
        if errs:
            elig = False
            why += errs
        fit, fwhy = True, []
        label = (names or {}).get(fund, fund).lower()
        if g in ("equity", "passive"):
            need = HIGH_RISK_EQUITY_MIN_HORIZON if any(w in label for w in HIGH_RISK_WORDS) else EQUITY_MIN_HORIZON
            if alloc.equity <= 0:
                fit, fwhy = False, ["the proposed allocation has no equity"]
            elif horizon_years < need:
                fit, fwhy = False, [f"horizon {horizon_years:g} years is shorter than the {need:g}-year minimum for this kind of equity fund"]
        elif g == "hybrid":
            if horizon_years < HYBRID_MIN_HORIZON:
                fit, fwhy = False, [f"horizon {horizon_years:g} years is shorter than the {HYBRID_MIN_HORIZON:g}-year minimum for hybrid funds"]
        elif g == "debt":
            dur = table.loc[fund].get("mod_duration")
            aaa = table.loc[fund].get("aaa_share")
            if alloc.debt + alloc.cash <= 0:
                fit, fwhy = False, ["the proposed allocation has no debt or cash"]
            if pd.notna(dur) and dur > horizon_years:
                fit, fwhy = False, fwhy + [f"modified duration {dur:.1f} years is longer than the {horizon_years:g}-year horizon"]
            if pd.notna(aaa) and aaa < MIN_AAA_CONSERVATIVE and profile_index <= 1:
                fit, fwhy = False, fwhy + [f"AAA/sovereign share {aaa:.0%} is below the {MIN_AAA_CONSERVATIVE:.0%} guide for a conservative profile"]
        else:      # gold, silver, international and fund-of-funds
            fwhy = [f"gold, silver and international funds are a satellite holding (keep within about {SATELLITE_MAX:.0%}); not a substitute for emergency liquidity"]
        head = "Eligible: history and data checks passed." if elig else "Not scored: " + "; ".join(why) + "."
        if g == "other":
            tail = "Note: " + fwhy[0] + "."
        elif fit:
            tail = "Fits: category and horizon suit the proposed allocation."
        else:
            tail = "Does not fit: " + "; ".join(fwhy) + "."
        rows.append({"Fund": fund, "Group": g, "Research-eligible": elig, "Fits investor": fit, "Why": f"{head} {tail}"})
    return pd.DataFrame(rows).set_index("Fund")
