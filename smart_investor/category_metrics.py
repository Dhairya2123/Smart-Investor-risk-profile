"""Category-specific fund metrics beyond fund_analytics: downside risk, alpha, tracking, and debt stress tests.

All functions take plain NAV series (and a benchmark where relevant) and return floats or small tables. Results depend on the window and the
benchmark chosen; the benchmark's return type (price vs total return) should match the fund.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import fund_analytics as fa

TRADING_DAYS = 252


def downside_deviation(nav: pd.Series, mar: float = 0.0) -> float:
    """Annualised standard deviation of returns below the minimum acceptable return `mar` (annual)."""
    r = fa.daily_returns(nav)
    if r.empty:
        return float("nan")
    d = (r - mar / TRADING_DAYS).clip(upper=0)
    return float(np.sqrt((d ** 2).mean()) * np.sqrt(TRADING_DAYS))


def sortino(nav: pd.Series, rf: float = fa.DEFAULT_RF) -> float:
    dd = downside_deviation(nav, rf)
    return float((fa.cagr(nav) - rf) / dd) if dd and dd == dd and dd > 0 else float("nan")


def _aligned(nav: pd.Series, bench: pd.Series) -> pd.DataFrame:
    return pd.concat({"f": fa.daily_returns(nav), "b": fa.daily_returns(bench)}, axis=1, join="inner").dropna()


def alpha_beta(nav: pd.Series, bench: pd.Series, rf: float = fa.DEFAULT_RF) -> tuple[float, float]:
    """Jensen's alpha (annualised) and beta on overlapping daily returns. NaN when fewer than 60 common observations."""
    df = _aligned(nav, bench)
    if len(df) < 60 or df["b"].var() == 0:
        return float("nan"), float("nan")
    b = float(df["f"].cov(df["b"]) / df["b"].var())
    rf_d = rf / TRADING_DAYS
    a = float(((df["f"] - rf_d).mean() - b * (df["b"] - rf_d).mean()) * TRADING_DAYS)
    return a, b


def information_ratio(nav: pd.Series, index: pd.Series) -> float:
    """Annualised mean active return divided by annualised tracking error."""
    prices = pd.concat([nav, index], axis=1, join="inner").dropna().sort_index()
    returns = prices.pct_change().dropna()
    active = returns.iloc[:, 0] - returns.iloc[:, 1]
    if len(active) < 60 or active.std() < 1e-12:
        return float("nan")
    return float(active.mean() / active.std() * np.sqrt(TRADING_DAYS))


def tracking_error(nav: pd.Series, index: pd.Series) -> float:
    """Annualised standard deviation of daily return differences between fund and index."""
    df = _aligned(nav, index)
    return float((df["f"] - df["b"]).std() * np.sqrt(TRADING_DAYS)) if len(df) >= 60 else float("nan")


def tracking_difference(nav: pd.Series, index: pd.Series) -> float:
    """Annualised return of the fund minus that of the index over the common period (negative = the fund lagged)."""
    df = _aligned(nav, index)
    if len(df) < 60:
        return float("nan")
    yrs = len(df) / TRADING_DAYS
    f, b = (1 + df["f"]).prod() ** (1 / yrs) - 1, (1 + df["b"]).prod() ** (1 / yrs) - 1
    return float(f - b)


def rate_shock_impact(modified_duration: float, shock_bp: float, convexity: float = 0.0) -> float:
    """Approximate price change for a parallel yield shift: -D x dy + 0.5 x C x dy^2 (dy in decimal). Positive shock_bp = yields rise."""
    dy = shock_bp / 10_000.0
    return -modified_duration * dy + 0.5 * convexity * dy ** 2


def debt_stress_table(modified_duration: float, shocks_bp=(-100, -50, 50, 100, 200), spread_bp=(50, 100, 200),
                      credit_share_exposed: float = 1.0) -> pd.DataFrame:
    """Illustrative duration-based impact of yield and credit-spread shocks. Credit spread shocks apply to `credit_share_exposed`
    of the portfolio (e.g. the non-sovereign share). Not a forecast."""
    rows = [{"Scenario": f"Yields {'+' if s > 0 else ''}{s} bp", "Approx. price change": rate_shock_impact(modified_duration, s)} for s in shocks_bp]
    rows += [{"Scenario": f"Credit spreads +{s} bp (non-sovereign share)", "Approx. price change": rate_shock_impact(modified_duration, s) * credit_share_exposed}
             for s in spread_bp]
    return pd.DataFrame(rows)
