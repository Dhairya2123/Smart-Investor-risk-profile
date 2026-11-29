"""Suitability status: one explicit, explainable verdict built from the risk result and goal feasibility.

It does not average scores or hide conflicts: low capacity and low tolerance each constrain the profile (min rule in risk_engine),
a goal that needs more risk than allowed is reported as a SHORTFALL with options, never solved by silently raising risk.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .goal import GoalFeasibility
from .risk_engine import RiskResult

STATUSES = ("Provisional", "Goal shortfall", "Mismatch: review", "Suitable with cautions", "Consistent")


@dataclass
class Suitability:
    status: str
    headline: str
    reasons: list[str] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)


def assess_suitability(risk: RiskResult, feas: GoalFeasibility | None = None, health: list[dict] | None = None) -> Suitability:
    reasons: list[str] = []
    actions: list[str] = []
    watch = [h for h in (health or []) if h.get("status") == "Watch"]

    gap_cap_tol = abs(risk.capacity - risk.tolerance)
    if risk.mismatch:
        reasons.append(f"Risk capacity ({risk.capacity:.0f}) and tolerance ({risk.tolerance:.0f}) differ materially; the lower one limits the profile.")
    if risk.required_return is None or not risk.goal_reachable:
        reasons.append("The goal needs a return that is not realistic for this horizon.")
    elif risk.required > risk.overall + 15:
        reasons.append(f"The goal needs more risk (required {risk.required:.0f}) than your profile allows ({risk.overall:.0f}).")
    for h in watch:
        reasons.append(f"{h['indicator']}: {h['display']}.")

    shortfall = feas is not None and not feas.feasible
    if shortfall:
        actions += list(feas.levers) if feas.levers else ["Increase contributions, extend the date, reduce the target or revisit assumptions."]
        reasons.append(f"At planning assumptions the plan falls short of the target by about ₹{feas.shortfall:,.0f}.")

    if risk.provisional:
        status, headline = "Provisional", "Provisional: some required answers are missing or contradictory, so treat the result as a draft."
    elif shortfall or risk.required_return is None or not risk.goal_reachable:
        status, headline = "Goal shortfall", "The goal does not fit within the risk limit. The profile has not been raised to close the gap."
    elif risk.mismatch:
        status, headline = "Mismatch: review", "Capacity and tolerance disagree. Review the answers and the lower limit before relying on the proposal."
    elif reasons:
        status, headline = "Suitable with cautions", "The profile and goal are consistent, with points to watch."
    else:
        status, headline = "Consistent", "Capacity, tolerance and goal are consistent at the stated assumptions."
    if gap_cap_tol >= 25 and not risk.mismatch:
        reasons.append("Capacity and tolerance differ by 25+ points.")
    return Suitability(status, headline, reasons, actions)
