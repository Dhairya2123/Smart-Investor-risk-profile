"""Profile-aware research for a single confirmed peer set."""
import re

import pandas as pd

from . import eligibility, fund_scoring
from .risk_engine import PROFILES


def profile_weights(group, profile):
    weights = {key: value[0] for key, value in fund_scoring.MODELS[group].items()}
    tilt = PROFILES.index(profile) - 2
    if group in ("equity", "hybrid"):
        weights["Downside protection"] -= tilt * .05
        weights["Benchmark-relative performance"] += tilt * .025
        weights["Rolling-return consistency"] += tilt * .025
    elif group == "debt":
        weights["Stability (drawdown, volatility)"] -= tilt * .025
        weights["Return consistency"] += tilt * .025
    return weights


def peer_problem(names, categories):
    if any(not categories[n].strip() for n in names):
        return "Enter a category for every fund in the factsheet."
    if len({categories[n].strip().casefold() for n in names}) != 1:
        return "Select funds from one category to compare them."
    labels = " ".join(names).lower()
    if re.search(r"\b(idcw|dividend payout|dividend reinvestment|bonus)\b", labels):
        return "Select growth options only. Distributions distort NAV comparisons."
    if re.search(r"\bdirect\b", labels) and re.search(r"\bregular\b", labels):
        return "Select either Direct or Regular plans."
    return None


def screen(table, category, group, issues, allocation, years, profile):
    """Apply constraints before computing any percentiles."""
    weights = profile_weights(group, profile)
    labels = {n: re.sub(r"[-_]", " ", f"{category} {n}").lower() for n in table.index}
    index = PROFILES.index(profile)
    checks = eligibility.evaluate(table, pd.Series(group, index=table.index), issues,
                                  allocation, years, index, labels)
    for n, row in table.iterrows():
        if not checks.at[n, "Fits investor"] or not checks.at[n, "Research-eligible"]:
            continue
        reason = None
        if pd.isna(row.get("history_years")):
            reason = "Missing NAV history."
        elif group in ("equity", "passive") and index < 2 and any(
                word in labels[n] for word in eligibility.HIGH_RISK_WORDS):
            reason = "Conservative profiles exclude mid-cap, small-cap and sector or thematic exposure."
        elif group == "debt" and (pd.isna(row.get("mod_duration")) or pd.isna(row.get("aaa_share"))):
            reason = "Enter modified duration and AAA/sovereign share to assess debt risk."
        elif group == "passive" and pd.isna(row.get("tracking_error")):
            reason = "Provide a matching benchmark with at least 60 overlapping returns."
        if reason:
            checks.loc[n, ["Fits investor", "Why"]] = [False, reason]
    peers = table.loc[checks["Research-eligible"] & checks["Fits investor"]]
    scores = pd.DataFrame()
    while len(peers) >= 2:
        result = fund_scoring.score_group(peers, group, weights)
        missing = result.index[result["Overall score"].isna()]
        if missing.empty:
            scores = result
            break
        checks.loc[missing, "Research-eligible"] = False
        checks.loc[missing, "Why"] = "Insufficient comparable data for 60% of model weight."
        peers = peers.drop(index=missing)
    return checks, scores, weights
