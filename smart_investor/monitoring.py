"""Monitoring: allocation drift, goal progress, portfolio XIRR, review triggers and material fund changes.

Produces review ALERTS only. Nothing here places, schedules or recommends a transaction, and short-term underperformance alone never
triggers a switch.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from .finance import xirr
from .risk_engine import future_value

DRIFT_THRESHOLD = 0.05
REVIEW_MONTHS = 12
FUND_CHANGE_RULES = {"expense_ratio": 0.0010, "mod_duration": 0.5, "aaa_share": 0.10}     # absolute change that counts as material
FUND_TEXT_FIELDS = ("mandate", "benchmark", "riskometer", "manager")


def allocation_drift(target: dict[str, float], current_values: dict[str, float], threshold: float = DRIFT_THRESHOLD) -> pd.DataFrame:
    total = sum(current_values.values())
    if total <= 0:
        raise ValueError("Current holdings must have a positive total value.")
    rows = []
    for k in sorted(set(target) | set(current_values)):
        t, c = target.get(k, 0.0), current_values.get(k, 0.0) / total
        d = c - t
        rows.append({"Sleeve": k.title(), "Target": t, "Current": c, "Drift (pp)": d * 100,
                     "Review": "Within range" if abs(d) <= threshold else ("Above target: review" if d > 0 else "Below target: review")})
    return pd.DataFrame(rows)


def goal_progress(current_value: float, target_future_value: float, years_left: float, monthly: float, assumed_return: float) -> dict:
    """Compare today's corpus with the value needed today to reach the target given the continuing contribution."""
    if years_left <= 0:
        reached = current_value >= target_future_value
        return {"on_track_value": target_future_value, "progress": current_value / target_future_value if target_future_value else float("nan"),
                "status": "Target reached" if reached else "Target date reached: shortfall", "gap": max(0.0, target_future_value - current_value)}
    fv_contrib = future_value(0.0, monthly, assumed_return, years_left)
    needed_now = max(0.0, (target_future_value - fv_contrib) / (1 + assumed_return) ** years_left)
    prog = current_value / needed_now if needed_now > 0 else float("inf")
    status = "Ahead of plan" if prog >= 1.10 else "On track" if prog >= 0.90 else "Behind plan"
    return {"on_track_value": needed_now, "progress": prog, "status": status, "gap": max(0.0, needed_now - current_value)}


MIN_XIRR_DAYS = 90


def xirr_problem(transactions: pd.DataFrame, current_value: float, as_of: date) -> str | None:
    """Why XIRR cannot be calculated meaningfully, or None when the inputs are adequate."""
    if current_value is None or current_value <= 0:
        return "enter the current holdings value (closing valuation) first."
    tx = transactions.dropna() if transactions is not None else pd.DataFrame()
    if len(tx) == 0:
        return "no dated investment or withdrawal records were entered."
    try:
        dates = [pd.Timestamp(d).date() for d in tx["date"]]
        amounts = [float(a) for a in tx["amount"]]
    except Exception:
        return "dates or amounts could not be read."
    if not any(a > 0 for a in amounts):
        return "at least one dated investment (positive amount) is required."
    if any(d > as_of for d in dates):
        return "a cash flow is dated in the future."
    if (as_of - min(dates)).days < MIN_XIRR_DAYS:
        return f"the first cash flow is less than {MIN_XIRR_DAYS} days old, so an annualised figure would be misleading."
    return None


def portfolio_xirr(transactions: pd.DataFrame, current_value: float, as_of: date) -> float:
    """transactions: columns date, amount (investments positive, withdrawals negative). Current value is the closing inflow."""
    flows = [(pd.Timestamp(r["date"]).date(), -float(r["amount"])) for _, r in transactions.iterrows()]
    flows.append((as_of, float(current_value)))
    return xirr(flows)


def material_changes(before: dict[str, dict], after: dict[str, dict]) -> list[str]:
    out = []
    for fund, b in before.items():
        a = after.get(fund)
        if a is None:
            out.append(f"{fund}: no longer in the latest data.")
            continue
        for f in FUND_TEXT_FIELDS:
            if f in b and f in a and b[f] != a[f]:
                out.append(f"{fund}: {f} changed from '{b[f]}' to '{a[f]}'.")
        for f, tol in FUND_CHANGE_RULES.items():
            if f in b and f in a and b[f] is not None and a[f] is not None and abs(a[f] - b[f]) >= tol:
                out.append(f"{fund}: {f.replace('_', ' ')} moved from {b[f]} to {a[f]}.")
    return out


def review_triggers(before: dict, after: dict, drift: pd.DataFrame | None = None, last_review: date | None = None, today: date | None = None) -> list[str]:
    """Reasons to reassess. `before`/`after` hold profile inputs (income_band, essential_expenses, goal_amount, goal_horizon, monthly_contribution...)."""
    out = []
    watch = {"income_band": "Income band", "essential_expenses": "Essential expenses", "family": "Dependants", "goal_amount": "Goal amount",
             "goal_horizon": "Goal date", "monthly_contribution": "Monthly contribution", "emi_share": "EMI share of income"}
    for k, label in watch.items():
        if k in before and k in after and before[k] != after[k]:
            out.append(f"{label} changed ({before[k]} to {after[k]}): reassess the profile.")
    if drift is not None and (drift["Review"] != "Within range").any():
        names = ", ".join(drift.loc[drift["Review"] != "Within range", "Sleeve"])
        out.append(f"Allocation drift beyond {DRIFT_THRESHOLD * 100:.0f} percentage points in: {names}.")
    if last_review is not None:
        today = today or date.today()
        months = (today.year - last_review.year) * 12 + today.month - last_review.month
        if months >= REVIEW_MONTHS:
            out.append(f"Last review was {months} months ago: an annual review is due.")
    return out
