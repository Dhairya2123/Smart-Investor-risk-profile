"""Cash-flow maths and financial-health indicators.

* xirr: dated cash flows -> annualised internal rate of return (Actual/365).
* Indicators (savings ratio, emergency cover, debt service ratio, liquidity gap) follow the roadmap definitions.
* The questionnaire collects BANDS, not exact figures, so indicators built from it use band mid-points and are marked approximate.
Thresholds for Strong / Adequate / Watch are illustrative and need validation before client use.
"""
from __future__ import annotations

from datetime import date, datetime

# ------------------------------------------------------------------ XIRR
def _as_date(d) -> date:
    return d.date() if isinstance(d, datetime) else d


def xnpv(rate: float, flows: list[tuple[date, float]]) -> float:
    t0 = _as_date(flows[0][0])
    return sum(a / (1 + rate) ** ((_as_date(d) - t0).days / 365.0) for d, a in flows)


def xirr(flows: list[tuple[date, float]]) -> float:
    """Annualised IRR of dated flows (investments negative, redemptions / current value positive). Raises ValueError if undefined."""
    if len(flows) < 2:
        raise ValueError("Need at least two cash flows.")
    flows = sorted(((_as_date(d), float(a)) for d, a in flows), key=lambda x: x[0])
    if not (any(a < 0 for _, a in flows) and any(a > 0 for _, a in flows)):
        raise ValueError("Cash flows need at least one investment (negative) and one redemption or current value (positive).")
    if flows[-1][0] == flows[0][0]:
        raise ValueError("All cash flows fall on the same date.")
    lo, hi = -0.9999, 10.0
    f_lo, f_hi = xnpv(lo, flows), xnpv(hi, flows)
    if f_lo * f_hi > 0:
        raise ValueError("XIRR could not be bracketed for these cash flows.")
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = xnpv(mid, flows)
        if abs(f_mid) < 1e-7:
            return mid
        if f_lo * f_mid < 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def cagr(pv: float, fv: float, years: float) -> float:
    """Single lump sum: (FV/PV)^(1/years) - 1."""
    if pv <= 0 or years <= 0:
        raise ValueError("Present value and years must be positive.")
    return (fv / pv) ** (1 / years) - 1


# ------------------------------------------------------------------ roadmap indicators
def savings_ratio(monthly_surplus: float, monthly_net_income: float) -> float:
    return monthly_surplus / monthly_net_income if monthly_net_income > 0 else float("nan")


def emergency_cover(liquid_emergency_savings: float, essential_monthly_expenses: float) -> float:
    """Months of essential expenses covered."""
    return liquid_emergency_savings / essential_monthly_expenses if essential_monthly_expenses > 0 else float("nan")


def debt_service_ratio(monthly_debt_payments: float, monthly_net_income: float) -> float:
    return monthly_debt_payments / monthly_net_income if monthly_net_income > 0 else float("nan")


def liquidity_gap(cash_needs_before_goal: float, available_liquid_resources: float) -> float:
    """Positive = shortfall (needs exceed liquid resources); zero or negative = covered."""
    return cash_needs_before_goal - available_liquid_resources


# ------------------------------------------------------------------ band mid-points from the questionnaire
INCOME_MID = {"Below ₹25,000": 20_000, "₹25,000–₹50,000": 37_500, "₹50,001–₹1,00,000": 75_000, "₹1,00,001–₹2,00,000": 150_000,
              "₹2,00,001–₹5,00,000": 350_000, "Above ₹5,00,000": 600_000}
EXPENSE_MID = {"Below ₹15,000": 12_000, "₹15,000–₹30,000": 22_500, "₹30,001–₹60,000": 45_000, "₹60,001–₹1,00,000": 80_000, "Above ₹1,00,000": 130_000}
SURPLUS_MID = {"More than 40%": 0.45, "26–40%": 0.33, "11–25%": 0.18, "1–10%": 0.055, "No consistent surplus": 0.0}
EMERGENCY_MONTHS_MID = {"No separate emergency savings": 0.0, "Less than 1 month": 0.5, "1–3 months": 2.0, "3–6 months": 4.5, "6–12 months": 9.0,
                        "More than 12 months": 15.0}
EMI_SHARE_MID = {"0%": 0.0, "Below 10%": 0.05, "10–20%": 0.15, "21–30%": 0.255, "31–40%": 0.355, "Above 40%": 0.45}
COMMITTED_SHARE_MID = {"Below 20%": 0.10, "20–35%": 0.275, "36–50%": 0.43, "Above 50%": 0.55}
NEAR_TERM_OBLIGATIONS = ("Yes, within 1 year", "Yes, in 1–3 years")
SHORT_WITHDRAWAL = ("Possibly, within 1 year", "Possibly, within 1–3 years")


def _status(value: float, strong: float, adequate: float, higher_is_better: bool = True) -> str:
    if value != value:
        return "Not available"
    if higher_is_better:
        return "Strong" if value >= strong else "Adequate" if value >= adequate else "Watch"
    return "Strong" if value <= strong else "Adequate" if value <= adequate else "Watch"


def health_snapshot(answers: dict) -> list[dict]:
    """Financial-health indicators from the questionnaire answers. Each row: indicator, value, display, status, note.

    Values come from banded answers (mid-points) unless an exact figure was entered, so they are approximate; the note says so. Questions answered
    "not sure" or "prefer not to disclose" produce no reading (never a made-up one). Returns [] if nothing usable was answered.
    """
    rows: list[dict] = []
    income = answers.get("monthly_income") or INCOME_MID.get(answers.get("income_band"))
    essential = answers.get("essential_expenses") or EXPENSE_MID.get(answers.get("expense_band"))
    exact_note = "exact figure entered" if answers.get("essential_expenses") else "band mid-point"

    sr = SURPLUS_MID.get(answers.get("predictable_surplus"))
    if sr is not None:
        rows.append({"indicator": "Savings ratio", "value": sr, "display": f"{sr:.0%} of income predictable after essentials",
                     "status": _status(sr, 0.20, 0.10), "note": "Band mid-point (surplus ÷ income). 20%+ strong, 10%+ adequate (illustrative)."})
    months = EMERGENCY_MONTHS_MID.get(answers.get("emergency_fund"))
    if months is not None:
        target = 9.0 if (answers.get("income_stability") in ("Variable / seasonal", "Uncertain or recently disrupted")
                         or answers.get("family") == "3 or more financial dependants") else 6.0
        rows.append({"indicator": "Emergency cover", "value": months, "display": f"{months:.1f} months (target ~{target:.0f})",
                     "status": _status(months, target, target / 2), "note": "Liquid emergency savings ÷ essential monthly expenses; target is higher with dependants or unstable income."})
    ds = EMI_SHARE_MID.get(answers.get("emi_share"))
    if ds is not None:
        rows.append({"indicator": "Debt service ratio", "value": ds, "display": f"{ds:.0%} of net income",
                     "status": _status(ds, 0.20, 0.35, higher_is_better=False), "note": "Monthly EMIs ÷ net income (band mid-point). Up to 20% strong, up to 35% adequate (illustrative)."})
    cs = COMMITTED_SHARE_MID.get(answers.get("committed_share"))
    if cs is not None:
        rows.append({"indicator": "Committed obligations", "value": cs, "display": f"{cs:.0%} of income",
                     "status": _status(cs, 0.35, 0.50, higher_is_better=False), "note": "EMIs plus essential obligations ÷ income (band mid-point)."})
    if income and essential and income > 0:
        ess_share = essential / income
        rows.append({"indicator": "Essential expenses share", "value": ess_share, "display": f"{ess_share:.0%} of net income (₹{essential:,.0f} a month)",
                     "status": _status(ess_share, 0.50, 0.70, higher_is_better=False),
                     "note": f"Essential spending ÷ income ({exact_note}). A high share leaves little room for market losses."})
    if essential and months is not None:
        est_liquid = months * essential
        rows.append({"indicator": "Estimated emergency fund", "value": est_liquid, "display": f"≈ ₹{est_liquid:,.0f}",
                     "status": "Info", "note": "Months of cover × essential expenses; an estimate from banded answers."})
    if income and essential:
        emi = (ds or 0.0) * income
        invest = income - essential - emi
        rows.append({"indicator": "Investable surplus", "value": invest, "display": f"≈ ₹{max(invest, 0):,.0f} a month" if invest > 0 else "No surplus after essentials and EMIs",
                     "status": "Info" if invest > 0 else "Watch", "note": "Income − essential expenses − EMIs, from bands unless exact figures were entered."})
    near = answers.get("known_obligation") in NEAR_TERM_OBLIGATIONS or answers.get("essential_withdrawal") in SHORT_WITHDRAWAL
    if answers.get("known_obligation") is not None or answers.get("essential_withdrawal") is not None:
        if near and months is not None and months < 3:
            st_, disp = "Watch", "Near-term needs with limited liquid resources"
        elif near:
            st_, disp = "Adequate", "Near-term needs are flagged; liquid resources look reasonable"
        else:
            st_, disp = "Strong", "No near-term cash needs flagged"
        rows.append({"indicator": "Liquidity gap", "value": None, "display": disp, "status": st_,
                     "note": "Cash needs before the goal date vs liquid resources. An exact rupee gap needs dated needs; the questionnaire gives bands only."})
    return rows
