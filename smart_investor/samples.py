"""Sample investors for demos and tests (all fictional). Built on the version 2.0 questionnaire."""
from __future__ import annotations

from .questionnaire import ALL_QUESTIONS, NONE_EXPECTED, QUESTIONS_BY_KEY

DEFAULT_NUMBERS = {"essential_expenses": 30_000.0, "monthly_income": 120_000.0, "goal_amount": 2_000_000.0,
                   "invested": 500_000.0, "monthly_contribution": 20_000.0}

DEFAULT_CONTEXT = {
    "age": "35–44", "employment": "Salaried — permanent", "decision_maker": "I decide independently",
    "income_band": "₹1,00,001–₹2,00,000", "expense_band": "₹30,001–₹60,000", "lifestyle": "Balanced; some discretionary spending",
    "loans": "₹10–25 lakh", "assets_held": ["Mutual funds"], "purposes": ["Wealth creation"], "goal_horizon": "7–10 years",
    "target_known": "Yes, both amount and date are known", "goal_flexibility": "Small changes possible",
    "shortfall_preference": "Increase monthly contribution", "future_amount_known": "Rough estimate only",
    "regular_investment": "₹10,001–₹25,000", "plan_levers": ["Increase monthly SIP"], "inflation_choice": "6%",
    "goal_basis": "In today's money (rises with inflation)", "risk_understanding": "Yes, clearly", "preferences": ["No specific preference"],
    "best_knowledge": "Yes", "understands_update": "Yes",
}


def _closest(q, target):
    scored = [(abs(s - target), label) for label, s in q.options.items() if s is not None]
    return min(scored)[1]


def uniform_answers(mode: str = "mid") -> dict:
    """Answers for every question. mode: 'min' (most cautious), 'max' (most risk-seeking/strongest), 'mid'."""
    a: dict = {}
    for q in ALL_QUESTIONS:
        if q.key in DEFAULT_NUMBERS:
            a[q.key] = DEFAULT_NUMBERS[q.key]
        elif q.key in DEFAULT_CONTEXT:
            a[q.key] = DEFAULT_CONTEXT[q.key]
        elif q.kind == "number":
            a[q.key] = None
        elif q.kind == "text":
            a[q.key] = ""
        elif q.kind == "multi":
            if q.key == "expected_expenses":
                a[q.key] = {"min": ["Home purchase / renovation", "Marriage / family event", "Education"],
                            "mid": ["Home purchase / renovation"], "max": [NONE_EXPECTED]}[mode]
            elif q.key == "categories_used":
                a[q.key] = {"min": ["None"], "mid": ["Large cap / index", "Flexi cap / multi cap"],
                            "max": ["Overnight / liquid / money market", "Short / medium / long duration debt", "Large cap / index",
                                    "Flexi cap / multi cap", "Mid cap / small cap", "Hybrid / balanced advantage"]}[mode]
            else:
                a[q.key] = list(q.options)[:1]
        elif q.scored:
            scores = [s for s in q.options.values() if s is not None]
            target = {"min": min(scores), "max": max(scores), "mid": 55}[mode]
            a[q.key] = _closest(q, target)
        else:
            a[q.key] = list(q.options)[0]
    return a


def with_overrides(base: dict, **overrides) -> dict:
    out = dict(base)
    for k, v in overrides.items():
        q = QUESTIONS_BY_KEY[k]
        if q.kind == "single" and v not in q.options:
            raise KeyError(f"{k}: {v!r} is not an option")
        out[k] = v
    return out


def _persona(**overrides):
    return with_overrides(uniform_answers("mid"), **overrides)


PERSONAS_FULL: dict[str, dict] = {
    "Young salaried, long horizon, calm in a crash": _persona(
        age="25–34", family="Single, no financial dependants", income_stability="Very stable; predictable each month",
        predictable_surplus="26–40%", emergency_fund="6–12 months", expected_expenses=["Marriage / family event"],
        income_reduction="Up to 10%", emi_share="Below 10%", financial_investments="₹5–15 lakh", asset_share="10–25%",
        essential_withdrawal="No", untouched="Yes, for more than 10 years", goal_horizon="More than 10 years",
        reaction_10pct="Continue the planned SIP / investment", reaction_5_to_4_lakh="Comfortable if the goal and horizon remain unchanged",
        return_attitude="I accept some fluctuations for higher long-term growth",
        underperformance="Stay invested if the original thesis and goal remain valid", past_correction="Yes, and I stayed invested",
        tolerable_decline="16–20%", check_frequency="Monthly", priority="Maximising long-term growth despite volatility",
        job_security="Reasonably secure", income_gap_cover="6–12 months", committed_share="Below 20%",
        known_obligation="No known obligation for 5+ years", loss_impact="Only discretionary spending would be affected",
        insurance="Yes, reviewed recently", mf_years="3–5 years", categories_used=["Large cap / index", "Flexi cap / multi cap"],
        goal_amount=5_000_000.0, invested=400_000.0, monthly_contribution=25_000.0),
    "Near-retirement, needs money soon": _persona(
        age="55–60", family="Retired / financially supporting family", employment="Retired / pension",
        income_stability="Mostly stable with occasional variation", predictable_surplus="1–10%", emergency_fund="3–6 months",
        expected_expenses=["Medical / family care"], income_reduction="11–25%", emi_share="0%", financial_investments="₹15–50 lakh",
        asset_share="51–75%", essential_withdrawal="Possibly, within 1–3 years", untouched="Possibly for 1–2 years",
        goal_horizon="1–3 years", goal_flexibility="Cannot change amount or date", reaction_10pct="Sell some investments",
        reaction_5_to_4_lakh="Very uncomfortable", return_attitude="I prefer stability, even if returns are lower",
        underperformance="Switch to a recent top performer", past_correction="Yes, and I stopped new investments",
        tolerable_decline="Up to 5%", check_frequency="Daily", priority="Avoiding losses", job_security="Reasonably secure",
        income_gap_cover="3–6 months", committed_share="20–35%", known_obligation="Yes, in 1–3 years", loss_impact="Yes, somewhat",
        insurance="Partially / needs review", mf_years="More than 5 years",
        categories_used=["Overnight / liquid / money market", "Short / medium / long duration debt"],
        goal_amount=1_500_000.0, invested=1_200_000.0, monthly_contribution=0.0, regular_investment="Irregular / lump sum only",
        goal_basis="A fixed future amount"),
    "Brave but financially fragile": _persona(
        employment="Professional / freelancer", family="3 or more financial dependants", income_stability="Uncertain or recently disrupted",
        predictable_surplus="No consistent surplus", emergency_fund="No separate emergency savings",
        expected_expenses=["Education", "Medical / family care"], income_reduction="More than 50% / income may stop", emi_share="Above 40%",
        financial_investments="Below ₹1 lakh", asset_share="Above 75%", essential_withdrawal="Possibly, within 1 year",
        untouched="No, I may need the money", goal_horizon="3–5 years", reaction_10pct="Invest more if my financial situation allows",
        reaction_5_to_4_lakh="I understand this can happen and can tolerate it",
        return_attitude="I accept significant fluctuations for potentially higher growth",
        underperformance="Stay invested if the original thesis and goal remain valid",
        past_correction="Yes, and I invested more after reviewing my finances", tolerable_decline="More than 30%",
        check_frequency="Quarterly or less", priority="Maximising long-term growth despite volatility", job_security="Highly variable / at risk",
        income_gap_cover="Less than 1 month", committed_share="Above 50%", known_obligation="Yes, within 1 year", loss_impact="Yes, significantly",
        insurance="No", mf_years="1–3 years", goal_amount=2_000_000.0, invested=100_000.0, monthly_contribution=5_000.0,
        regular_investment="₹2,000–₹5,000", essential_expenses=25_000.0, monthly_income=30_000.0, income_band="₹25,000–₹50,000"),
    "Mid-career family, balanced": _persona(),
}


# The short questionnaire scores these answers normally, including the liquidity cap.
_calm = PERSONAS_FULL["Young salaried, long horizon, calm in a crash"]
_family = PERSONAS_FULL["Mid-career family, balanced"]
BRIEF_EXAMPLES = {
    "Meera · Retirement in 2 years": dict(
        PERSONAS_FULL["Near-retirement, needs money soon"], goal_years=2.0,
        purposes=["Retirement"], goal_amount=1_300_000.0),
    "Kabir · Home deposit in 4 years": dict(
        _family, goal_years=4.0, goal_horizon="3–5 years", purposes=["Home purchase"],
        goal_amount=1_600_000.0, goal_basis="A fixed future amount",
        reaction_10pct="Sell some investments", reaction_5_to_4_lakh="Very uncomfortable",
        tolerable_decline="Up to 5%", return_attitude="I prefer stability, even if returns are lower"),
    "Priya · Education in 8 years": dict(
        _family, goal_years=8.0, purposes=["Education"], untouched="Yes, for 5–10 years",
        known_obligation="No known obligation for 5+ years", essential_withdrawal="No"),
    "Arjun · Wealth creation over 12 years": dict(_calm, goal_years=12.0),
    "Nisha · Long-term growth over 18 years": dict(
        _calm, goal_years=18.0, goal_amount=10_000_000.0, monthly_contribution=30_000.0,
        reaction_10pct="Invest more if my financial situation allows",
        reaction_5_to_4_lakh="I understand this can happen and can tolerate it",
        tolerable_decline="21–30%", return_attitude="I accept significant fluctuations for potentially higher growth"),
    "Ravi · High tolerance with limited savings": dict(
        PERSONAS_FULL["Brave but financially fragile"], goal_years=4.0),
}
