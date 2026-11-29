"""Data-quality checks for scheme and NAV data, plus provenance (source, as-of date, retrieval time).

Checks: duplicate dates, non-positive NAVs, missing-date gaps, implausible one-day jumps, stale latest NAV, too-short history,
and across a set of schemes: duplicate scheme names/codes and mixed plan / option. Severity "error" makes a series ineligible for scoring.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone

import pandas as pd

STALE_DAYS = 7              # latest NAV older than this (calendar days) is stale
GAP_DAYS = 10               # a hole of this many calendar days or more between consecutive NAVs
JUMP = 0.25                 # one-day move beyond +/-25% is suspicious (bonus, split, bad print)
MIN_HISTORY_YEARS = 1.0


@dataclass
class Issue:
    series: str
    severity: str           # "error" | "warning"
    code: str
    message: str


def check_nav(name: str, nav: pd.Series, today: date | None = None) -> list[Issue]:
    today = today or date.today()
    out: list[Issue] = []
    if nav is None or len(nav) == 0:
        return [Issue(name, "error", "empty", "No NAV data.")]
    s = nav.dropna()
    if not s.index.is_monotonic_increasing:
        out.append(Issue(name, "warning", "unsorted", "Dates were not in order."))
    if s.index.duplicated().any():
        out.append(Issue(name, "error", "duplicate_dates", f"{int(s.index.duplicated().sum())} duplicate NAV dates."))
    if (s <= 0).any():
        out.append(Issue(name, "error", "non_positive", "NAV values of zero or below."))
    s = s[~s.index.duplicated()].sort_index()
    if len(s) > 1:
        gaps = s.index.to_series().diff().dt.days.dropna()
        big = gaps[gaps >= GAP_DAYS]
        if len(big):
            out.append(Issue(name, "warning", "missing_dates", f"{len(big)} gap(s) of {GAP_DAYS}+ days between NAVs (longest {int(big.max())} days)."))
        pos = s[s > 0]
        jumps = pos.pct_change().abs().dropna()
        if (jumps > JUMP).any():
            out.append(Issue(name, "warning", "jump", f"{int((jumps > JUMP).sum())} one-day move(s) above {JUMP:.0%}; check for bonus, split or data errors."))
    age = (today - s.index[-1].date()).days
    if age > STALE_DAYS:
        out.append(Issue(name, "error" if age > 30 else "warning", "stale", f"Latest NAV is {age} days old ({s.index[-1].date()})."))
    yrs = (s.index[-1] - s.index[0]).days / 365.25
    if yrs < MIN_HISTORY_YEARS:
        out.append(Issue(name, "error", "short_history", f"Only {yrs:.1f} years of history."))
    return out


def check_scheme_set(meta: dict[str, dict]) -> list[Issue]:
    """Checks across the selected schemes. meta[name] may hold code, plan, option."""
    out: list[Issue] = []
    names = list(meta)
    low = [n.strip().lower() for n in names]
    for n in sorted({n for n in low if low.count(n) > 1}):
        out.append(Issue(n, "error", "duplicate_scheme", "The same scheme appears more than once."))
    codes = [str(m.get("code")) for m in meta.values() if m.get("code") is not None]
    for c in sorted({c for c in codes if codes.count(c) > 1}):
        out.append(Issue(c, "error", "duplicate_code", f"Scheme code {c} appears more than once."))
    plans = {m.get("plan") for m in meta.values() if m.get("plan")}
    options = {m.get("option") for m in meta.values() if m.get("option")}
    if len(plans) > 1:
        out.append(Issue("selection", "warning", "plan_mix", "Direct and Regular plans are mixed; compare like with like."))
    if len(options) > 1:
        out.append(Issue("selection", "warning", "option_mix", "Growth and IDCW/bonus options are mixed; IDCW NAVs distort returns."))
    return out


def issues_table(issues: list[Issue]) -> pd.DataFrame:
    return pd.DataFrame([{"Series": i.series, "Severity": i.severity.title(), "Check": i.code, "Detail": i.message} for i in issues],
                        columns=["Series", "Severity", "Check", "Detail"])


def provenance(source: str, nav: pd.Series | None = None, retrieved_at: datetime | None = None) -> dict:
    """Source, as-of date and retrieval timestamp for a dataset (stored with every analysis)."""
    return {"source": source, "as_of": (nav.dropna().index[-1].date().isoformat() if nav is not None and len(nav.dropna()) else None),
            "retrieved_at": (retrieved_at or datetime.now(timezone.utc)).isoformat(timespec="seconds")}
