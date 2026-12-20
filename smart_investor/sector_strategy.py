"""Historical comparison of confirmed same-sector Growth peers."""
import numpy as np
import pandas as pd

from . import data_quality, dry_periods, fund_analytics, scheme_catalog, scorecard
from .eligibility import HIGH_RISK_EQUITY_MIN_HORIZON
from .risk_engine import PROFILES

WEIGHTS = {"1Y return": .10, "3Y CAGR": .20, "5Y CAGR": .20,
           "Median rolling 3Y": .15, "Worst drawdown": .10,
           "Longest below peak (days)": .15, "Negative 1Y windows": .10}
LOWER = {"Longest below peak (days)", "Negative 1Y windows"}


def eligible(risk):
    return bool(risk and risk.tolerance_level == "High" and risk.profile in PROFILES[3:]
                and risk.liquidity_horizon >= HIGH_RISK_EQUITY_MIN_HORIZON)


def sector_category(category):
    return any(word in category.lower() for word in ("sector", "thematic"))


def compare(navs, today=None):
    """Use five calendar years ending on the latest common NAV date."""
    valid, excluded = {}, {}
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    for name, nav in navs.items():
        problems = [i.message for i in data_quality.check_nav(name, nav, today.date())
                    if i.severity == "error" or i.code == "stale"]
        s = fund_analytics.clean_nav(nav)
        if problems or s.empty or not np.isfinite(s).all() or s.index[-1] > today:
            excluded[name] = " ".join(problems) or "Invalid NAV or date."
        elif s.index[0] > s.index[-1] - pd.DateOffset(years=5):
            excluded[name] = "Needs five years of NAV history."
        elif scheme_catalog.parse_option(name) != "Growth":
            excluded[name] = "Growth options only."
        else:
            valid[name] = s
    if not valid:
        return pd.DataFrame(), excluded
    common = pd.concat(valid, axis=1, join="inner")
    if common.empty or (today - common.index[-1]).days > 10:
        raise ValueError("No recent common NAV date. Check the selected histories.")
    end = common.index[-1]
    start = end - pd.DateOffset(years=5)
    rows = {}
    for name, nav in valid.items():
        s = nav.loc[:end]
        s = s.loc[s.index.asof(start):]
        if s.index.to_series().diff().dt.days.max() > 10 or len(s) < 1000:
            excluded[name] = "Insufficient daily NAV coverage or a gap over ten days."
            continue
        dd = dry_periods.underwater_summary(s, min_depth=0)
        dry = dry_periods.dry_spell_summary(s)
        returns = {y: fund_analytics.rolling_returns(s, y) for y in (1, 3, 5)}
        rows[name] = {
            "1Y return": returns[1].iloc[-1], "3Y CAGR": returns[3].iloc[-1],
            "5Y CAGR": returns[5].iloc[-1], "Median rolling 3Y": returns[3].median(),
            "Worst drawdown": dd["max_drawdown"],
            "Longest below peak (days)": round(dd["longest_underwater_years"] * dry_periods.DAYS_PER_YEAR),
            "Current below peak (days)": round(dd["years_since_high"] * dry_periods.DAYS_PER_YEAR),
            "Negative 1Y windows": dry["pct_dry"],
            "Longest negative 1Y spell (days)": round(dry["longest_years"] * dry_periods.DAYS_PER_YEAR),
            "As of": end.date().isoformat()}
    result = pd.DataFrame.from_dict(rows, orient="index").rename_axis("Fund")
    if len(result) >= 2:
        score = sum(w * scorecard.percentile_scores(result[k], -1 if k in LOWER else 1)
                    for k, w in WEIGHTS.items())
        result.insert(0, "Score", score.round(2))
        result.insert(0, "Rank", result.Score.rank(ascending=False, method="min").astype(int))
        result = result.sort_values("Rank")
    return result, excluded
