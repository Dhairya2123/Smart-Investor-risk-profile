"""Portfolio builder: turn an amount (lump sum and/or monthly SIP) into rupee holdings by fund category, and project illustrative
values at 1, 3, 5 and 10 years.

IMPORTANT: the return and volatility figures are ILLUSTRATIVE planning assumptions (editable in the app), not forecasts, and
they are not the past returns of any named scheme. Projections are before tax, treat the assumed returns as net of fund expenses,
and assume no withdrawals and no rebalancing (each category simply compounds). The low/high cases are a typical range, not a
worst or best case: markets can do worse than the low case, especially over one year.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .allocation import Allocation
from .funds_catalog import CATEGORIES, PROFILE_MIX
from .risk_engine import future_value

HORIZONS = (1, 3, 5, 10)

# category key -> (expected annual return, annual volatility). Illustrative, net of fund expenses, before tax.
CATEGORY_ASSUMPTIONS: dict[str, tuple[float, float]] = {
    "liquid": (0.060, 0.004), "short_duration": (0.068, 0.015), "banking_psu": (0.070, 0.020), "corporate_bond": (0.072, 0.022),
    "gilt": (0.070, 0.040), "nifty50": (0.110, 0.160), "flexi": (0.120, 0.170), "large_mid": (0.125, 0.180),
    "midcap": (0.135, 0.210), "smallcap": (0.140, 0.250), "conservative_hybrid": (0.080, 0.050), "equity_savings": (0.075, 0.040),
    "balanced_advantage": (0.095, 0.090), "aggressive_hybrid": (0.110, 0.130), "elss": (0.125, 0.190),
}
_SAME_SLEEVE_CORR = {"equity": 0.85, "debt": 0.60, "cash": 1.0}
_CROSS_CORR = 0.10        # equity vs debt
MIN_PLAUSIBLE_RETURN = -0.90


def _round_amounts(weights: list[float], total: float, step: int = 100) -> list[float]:
    """Round each rupee amount to `step`, then push the rounding difference onto the largest holding so the amounts sum to the total."""
    raw = [w * total for w in weights]
    out = [round(x / step) * step for x in raw]
    if out:
        out[int(np.argmax(raw))] += round(total) - sum(out)
    return out


def holdings(profile: str, alloc: Allocation, lump: float, monthly: float) -> pd.DataFrame:
    """One row per fund category: sleeve, weight, lump-sum amount and monthly SIP amount."""
    if lump < 0 or monthly < 0 or lump + monthly <= 0:
        raise ValueError("Enter a lump sum and/or a monthly amount greater than zero.")
    rows = []
    for sleeve, w in (("equity", alloc.equity), ("debt", alloc.debt), ("cash", alloc.cash)):
        for key, share in PROFILE_MIX[profile][sleeve]:
            if w * share > 1e-9:
                rows.append({"key": key, "Category": CATEGORIES[key].name, "Sleeve": sleeve.title(), "Weight": w * share})
    df = pd.DataFrame(rows)
    df["Lump sum (₹)"] = _round_amounts(list(df["Weight"]), lump)
    df["Monthly SIP (₹)"] = _round_amounts(list(df["Weight"]), monthly, step=10)
    return df


def portfolio_volatility(df: pd.DataFrame, assumptions: dict[str, tuple[float, float]] | None = None) -> float:
    """Annual volatility of the mix using a simple correlation model (same-sleeve and cross-sleeve correlations above)."""
    a = assumptions or CATEGORY_ASSUMPTIONS
    w = df["Weight"].to_numpy()
    vol = np.array([a[k][1] for k in df["key"]])
    sl = [s.lower() for s in df["Sleeve"]]
    n = len(df)
    corr = np.eye(n)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if sl[i] == sl[j]:
                corr[i, j] = _SAME_SLEEVE_CORR[sl[i]] if sl[i] != "cash" else 1.0
            elif "cash" in (sl[i], sl[j]):
                corr[i, j] = 0.0
            else:
                corr[i, j] = _CROSS_CORR
    cov = corr * np.outer(vol, vol)
    return float(math.sqrt(max(w @ cov @ w, 0.0)))


def _fv_total(df: pd.DataFrame, shift: float, years: float, a: dict) -> float:
    return sum(future_value(r["Lump sum (₹)"], r["Monthly SIP (₹)"], max(a[r["key"]][0] + shift, MIN_PLAUSIBLE_RETURN), years)
               for _, r in df.iterrows())


def _implied_rate(total: float, lump: float, monthly: float, years: float) -> float:
    """Annual rate that turns lump + SIP into `total` (bisection)."""
    lo, hi = -0.95, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if future_value(lump, monthly, mid, years) < total:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def project(df: pd.DataFrame, years: float, inflation: float = 0.06, assumptions: dict | None = None) -> dict:
    """Low / base / high value at `years`, in rupees, plus inflation-adjusted base value and implied annual return.

    The low/high cases shift every category's return by (portfolio volatility / sqrt(years)): the spread of an annualised
    return narrows as the holding period lengthens. It is a typical range under simple assumptions, not a bound.
    """
    a = assumptions or CATEGORY_ASSUMPTIONS
    lump, monthly = float(df["Lump sum (₹)"].sum()), float(df["Monthly SIP (₹)"].sum())
    delta = portfolio_volatility(df, a) / math.sqrt(years)
    base, low, high = _fv_total(df, 0.0, years, a), _fv_total(df, -delta, years, a), _fv_total(df, delta, years, a)
    invested = lump + monthly * round(years * 12)
    return {"years": years, "invested": invested, "low": low, "base": base, "high": high,
            "base_gain": base - invested, "base_real": base / (1 + inflation) ** years,
            "annual_return_base": _implied_rate(base, lump, monthly, years),
            "annual_return_low": _implied_rate(low, lump, monthly, years),
            "annual_return_high": _implied_rate(high, lump, monthly, years)}


def projection_table(df: pd.DataFrame, horizons=HORIZONS, inflation: float = 0.06, assumptions: dict | None = None) -> pd.DataFrame:
    rows = []
    for h in horizons:
        p = project(df, h, inflation, assumptions)
        rows.append({"Horizon (years)": h, "Invested (₹)": p["invested"], "Low case (₹)": p["low"], "Base case (₹)": p["base"],
                     "High case (₹)": p["high"], "Base gain (₹)": p["base_gain"], "Base value in today's money (₹)": p["base_real"],
                     "Annual return - low": p["annual_return_low"], "Annual return - base": p["annual_return_base"],
                     "Annual return - high": p["annual_return_high"]})
    return pd.DataFrame(rows)


def category_projection(df: pd.DataFrame, horizons=HORIZONS, assumptions: dict | None = None) -> pd.DataFrame:
    """Base-case value of each category at each horizon (categories compound separately; they sum to the portfolio base case)."""
    a = assumptions or CATEGORY_ASSUMPTIONS
    out = df[["Category", "Sleeve", "Weight", "Lump sum (₹)", "Monthly SIP (₹)"]].copy()
    out["Assumed return"] = [a[k][0] for k in df["key"]]
    out["Assumed volatility"] = [a[k][1] for k in df["key"]]
    for h in horizons:
        out[f"Base value after {h}y (₹)"] = [future_value(r["Lump sum (₹)"], r["Monthly SIP (₹)"], a[r["key"]][0], h) for _, r in df.iterrows()]
    return out


def fan(df: pd.DataFrame, max_years: int = 10, assumptions: dict | None = None) -> pd.DataFrame:
    """Year-by-year low / base / high values for a chart."""
    rows = [{"Year": 0, "Low": float(df["Lump sum (₹)"].sum()), "Base": float(df["Lump sum (₹)"].sum()), "High": float(df["Lump sum (₹)"].sum()), "Invested": float(df["Lump sum (₹)"].sum())}]
    for y in range(1, max_years + 1):
        p = project(df, y, 0.0, assumptions)
        rows.append({"Year": y, "Low": p["low"], "Base": p["base"], "High": p["high"], "Invested": p["invested"]})
    return pd.DataFrame(rows)
