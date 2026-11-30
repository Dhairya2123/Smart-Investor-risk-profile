"""A short, focused fund-category list by time horizon.

Long term (5+ years): 5-6 equity categories only (no debt or liquid when the investor opts out), optionally with an ELSS tax-saver slot.
Medium (3-5 years): a hybrid and short-debt mix. Short (under 3 years): debt categories only.
Output is a list of CATEGORIES to research, not named schemes to buy. Assumed returns are illustrative (see portfolio_builder).
"""
from __future__ import annotations

import pandas as pd

from .funds_catalog import CATEGORIES
from . import portfolio_builder as pb

LONG_YEARS, MEDIUM_YEARS = 5.0, 3.0
ELSS_80C_LIMIT = 150_000
MAX_ELSS_WEIGHT, MIN_ELSS_WEIGHT = 0.30, 0.05

# Equity core by profile (weights sum to 1 before the ELSS slot is carved out).
LONG_MIX: dict[str, list[tuple[str, float]]] = {
    "Conservative": [("nifty50", 0.40), ("flexi", 0.30), ("large_mid", 0.20), ("midcap", 0.10)],
    "Moderately Conservative": [("nifty50", 0.35), ("flexi", 0.30), ("large_mid", 0.25), ("midcap", 0.10)],
    "Moderate": [("nifty50", 0.30), ("flexi", 0.30), ("large_mid", 0.20), ("midcap", 0.20)],
    "Moderately Aggressive": [("nifty50", 0.25), ("flexi", 0.25), ("large_mid", 0.15), ("midcap", 0.20), ("smallcap", 0.15)],
    "Aggressive": [("nifty50", 0.20), ("flexi", 0.25), ("large_mid", 0.10), ("midcap", 0.25), ("smallcap", 0.20)],
}
HYBRID_SLOT = {"Conservative": 0.30, "Moderately Conservative": 0.25, "Moderate": 0.15, "Moderately Aggressive": 0.10, "Aggressive": 0.10}

TAX_NOTES = [
    "Equity funds (65%+ equity): gains on units held 12 months or less are taxed at 20%; above 12 months, 12.5% on gains over ₹1.25 lakh a year (no indexation).",
    "Debt funds bought on or after 1 April 2023: all gains are taxed at your income-tax slab rate, whatever the holding period.",
    "ELSS: up to ₹1.5 lakh a year is deductible under Section 80C, but only in the old tax regime; each instalment is locked in for 3 years. Gains after that are taxed like equity gains.",
    "Rates exclude surcharge and cess and change with each Budget. Verify with the Income Tax Department or a tax professional before acting. This is not tax advice.",
]


def horizon_mode(years: float) -> str:
    return "long" if years >= LONG_YEARS else "medium" if years >= MEDIUM_YEARS else "short"


def elss_weight(lump: float, monthly: float) -> float:
    """Share that fills the 80C limit for a year of investing, clipped to 5-30%."""
    annual = lump + 12 * monthly
    if annual <= 0:
        return MIN_ELSS_WEIGHT
    return min(MAX_ELSS_WEIGHT, max(MIN_ELSS_WEIGHT, ELSS_80C_LIMIT / annual))


def _norm(pairs: list[tuple[str, float]]) -> list[tuple[str, float]]:
    s = sum(w for _, w in pairs)
    return [(k, w / s) for k, w in pairs]


def pick(profile: str, years: float, exclude_debt: bool = True, include_elss: bool = False, max_funds: int = 6,
         lump: float = 0.0, monthly: float = 0.0) -> tuple[list[tuple[str, float]], list[str]]:
    """Return ([(category key, weight)], notes). At most `max_funds` categories (5 or 6 for the long-term list)."""
    if profile not in LONG_MIX:
        raise ValueError(f"Unknown profile: {profile}")
    max_funds = max(2, min(int(max_funds), 8))
    notes: list[str] = []
    mode = horizon_mode(years)
    if mode == "short":
        mix = [("liquid", 0.40), ("short_duration", 0.30), ("banking_psu", 0.30)] if years < 1 else \
              [("short_duration", 0.35), ("banking_psu", 0.35), ("corporate_bond", 0.30)]
        notes.append("Money needed within 3 years suits debt funds: equity can fall sharply and may not recover in time.")
        if include_elss:
            notes.append("ELSS is skipped: its 3-year lock-in does not fit a horizon under 3 years.")
        return _norm(mix), notes
    if mode == "medium":
        mix = [("balanced_advantage", 0.30), ("equity_savings", 0.20), ("short_duration", 0.30), ("corporate_bond", 0.20)]
        if profile in ("Moderate", "Moderately Aggressive", "Aggressive"):
            mix = [("nifty50", 0.25), ("balanced_advantage", 0.25), ("short_duration", 0.30), ("corporate_bond", 0.20)]
        notes.append("A 3-5 year goal sits between the two: a mix of hybrid/short debt (and some equity for higher-risk profiles) limits the damage of a bad stretch.")
        if exclude_debt:
            notes.append("You asked to avoid debt, but under 5 years some debt-oriented funds are included; stretch the horizon to 5+ years for an equity-only list.")
        return _norm(mix), notes
    core = list(LONG_MIX[profile])
    hybrid_w = 0.0
    if not exclude_debt:
        hybrid_w = HYBRID_SLOT[profile]
    elss_w = elss_weight(lump, monthly) if include_elss else 0.0
    slots = max_funds - (1 if include_elss else 0) - (1 if hybrid_w else 0)
    core = sorted(core, key=lambda kv: -kv[1])[: max(slots, 1)]
    core = _norm(core)
    eq_share = 1.0 - elss_w - hybrid_w
    out = [(k, w * eq_share) for k, w in core]
    if include_elss:
        out.append(("elss", elss_w))
    if hybrid_w:
        out.append(("balanced_advantage", hybrid_w))
        notes.append("A Balanced Advantage fund is included because you allowed some debt; it holds debt internally.")
    if exclude_debt:
        notes.append("No debt, liquid or cash funds are included. Hybrid funds are also left out because they hold debt inside.")
        if profile in ("Conservative", "Moderately Conservative"):
            notes.append(f"Your profile is {profile}: an all-equity list is riskier than the profile. Keep an emergency fund separately and be ready for falls of 30-40%.")
    if include_elss:
        notes.append(f"ELSS slot ≈ {elss_w:.0%} so that about ₹{min(ELSS_80C_LIMIT, lump + 12 * monthly):,.0f} a year goes to Section 80C (old regime). 3-year lock-in.")
    return sorted(out, key=lambda kv: -kv[1]), notes


def to_holdings(rows: list[tuple[str, float]], lump: float, monthly: float) -> pd.DataFrame:
    """Same shape as portfolio_builder.holdings so projections and charts can be reused. Hybrids are counted by their dominant sleeve."""
    sleeve_of = {"balanced_advantage": "Equity", "aggressive_hybrid": "Equity", "equity_savings": "Debt", "conservative_hybrid": "Debt"}
    recs = []
    for k, w in rows:
        c = CATEGORIES[k]
        sleeve = sleeve_of.get(k, c.sleeve.title() if c.sleeve != "hybrid" else "Equity")
        recs.append({"key": k, "Category": c.name, "Sleeve": sleeve, "Weight": w})
    df = pd.DataFrame(recs)
    df["Lump sum (₹)"] = pb._round_amounts(list(df["Weight"]), lump)
    df["Monthly SIP (₹)"] = pb._round_amounts(list(df["Weight"]), monthly, step=10)
    return df
