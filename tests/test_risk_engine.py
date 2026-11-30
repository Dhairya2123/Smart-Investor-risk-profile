from datetime import date

import pytest

from smart_investor import risk_engine as re_
from smart_investor.questionnaire import ALL_QUESTIONS, GoalInputs, InvestorInputs
from smart_investor.risk_engine import (assess, breadth_score, classify, future_value, horizon_score, level, pressure_score,
                                        required_return, required_score)
from smart_investor.samples import uniform_answers, with_overrides


def run(mode="mid", **ov):
    return assess(InvestorInputs(with_overrides(uniform_answers(mode), **ov)))


def test_future_value_zero_return():
    assert future_value(1000, 100, 0.0, 1) == pytest.approx(2200)


def test_future_value_lump_sum_only():
    assert future_value(1000, 0, 0.10, 2) == pytest.approx(1210, rel=1e-6)


def test_required_return_roundtrip():
    g = GoalInputs(1_000_000, 100_000, 5_000, 10, inflation_linked=False)
    r = required_return(g)
    assert future_value(100_000, 5_000, r, 10) == pytest.approx(1_000_000, rel=1e-4)


def test_required_return_uses_inflation_adjusted_target():
    flat = required_return(GoalInputs(2_000_000, 200_000, 10_000, 10, inflation_linked=False))
    infl = required_return(GoalInputs(2_000_000, 200_000, 10_000, 10, inflation_linked=True, inflation_rate=0.06))
    assert infl > flat


def test_required_return_goal_met_and_unreachable():
    assert required_return(GoalInputs(100_000, 200_000, 0, 5)) == 0.0
    assert required_return(GoalInputs(100_000_000, 1000, 100, 2)) is None


def test_required_score_bounds():
    assert required_score(0.0) == 0 and required_score(0.30) == 100 and required_score(None) == 100
    assert required_score(0.10) == pytest.approx(50)


@pytest.mark.parametrize("score,expected", [(0, "Conservative"), (19.9, "Conservative"), (20, "Moderately Conservative"),
                                             (45, "Moderate"), (65, "Moderately Aggressive"), (80, "Aggressive"), (100, "Aggressive")])
def test_classify_boundaries(score, expected):
    assert classify(score)[0] == expected


def test_levels():
    assert (level(10), level(35), level(64.9), level(65)) == ("Low", "Moderate", "Moderate", "High")


def test_helper_scores_monotonic():
    assert horizon_score(0.5) < horizon_score(2) < horizon_score(4) < horizon_score(8) < horizon_score(12)
    assert pressure_score(0) > pressure_score(1) > pressure_score(2) > pressure_score(3)
    assert breadth_score(0) < breadth_score(2) < breadth_score(6)


def test_most_cautious_is_conservative_and_strongest_is_aggressive():
    assert run("min").profile == "Conservative"
    assert run("max").profile == "Aggressive"


def test_overall_is_the_lower_of_capacity_and_tolerance_not_an_average():
    for mode in ("min", "mid", "max"):
        r = run(mode)
        assert r.overall == pytest.approx(min(r.capacity, r.tolerance))
        assert r.profile == min(r.capacity_profile, r.tolerance_profile, key=re_.PROFILES.index)


TOL_MAX = dict(reaction_10pct="Invest more if my financial situation allows", tolerable_decline="More than 30%")
CAP_LOW = dict(emergency_fund="No separate emergency savings", loss_impact="Yes, significantly", emi_share="Above 40%")


def test_high_tolerance_cannot_override_low_capacity():
    r = run("mid", **TOL_MAX, **CAP_LOW)
    assert r.capacity <= 40 and r.tolerance > r.capacity
    assert r.profile in ("Conservative", "Moderately Conservative")
    assert "TOLERANCE_ABOVE_CAPACITY" in r.codes and r.mismatch


def test_high_capacity_low_tolerance_follows_tolerance():
    r = run("max", reaction_10pct="Sell most investments to prevent further loss", tolerable_decline="Up to 5%")
    assert r.tolerance < r.capacity and r.overall == pytest.approx(r.tolerance)
    assert "CAPACITY_ABOVE_TOLERANCE" in r.codes


def test_required_risk_never_raises_profile_but_flags_mismatch():
    easy = run("min", goal_amount=400_000.0, invested=300_000.0, monthly_contribution=5_000.0)
    hard = run("min", goal_amount=20_000_000.0, invested=300_000.0, monthly_contribution=5_000.0)
    assert hard.profile == easy.profile and hard.overall == easy.overall
    assert hard.required > easy.required
    assert hard.mismatch and ("GOAL_UNREALISTIC" in hard.codes or "GOAL_RISK_GAP" in hard.codes)
    assert not any(c in easy.codes for c in ("GOAL_RISK_GAP", "GOAL_UNREALISTIC"))


def test_taking_more_risk_as_first_fix_is_flagged_not_obeyed():
    r = run("mid", shortfall_preference="Take more investment risk")
    base = run("mid")
    assert "RISK_AS_FIRST_FIX" in r.codes and r.overall == base.overall


@pytest.mark.parametrize("key,ans,cap", [("emergency_fund", "No separate emergency savings", 35), ("emergency_fund", "1–3 months", 50),
                                          ("emi_share", "Above 40%", 40), ("loss_impact", "Yes, significantly", 35)])
def test_capacity_caps(key, ans, cap):
    r = run("max", **{key: ans})
    assert r.capacity <= cap + 1e-9 and r.caps_applied


def test_short_horizon_caps_capacity():
    r = run("max", goal_horizon="1–3 years", goal_years=2.0)
    assert r.capacity <= 35 and r.liquidity_horizon <= 2.0


def test_effective_horizon_is_the_shorter_of_stated_and_goal():
    r = run("max", goal_horizon="More than 10 years", goal_years=3.0)
    assert r.liquidity_horizon == 3.0


def test_required_warnings_present():
    r = run("mid", emergency_fund="1–3 months", emi_share="31–40%", insurance="No", essential_expenses=40_000.0)
    for c in ("LOW_EMERGENCY_RESERVE", "HIGH_DEBT", "INSURANCE_GAP"):
        assert c in r.codes
    assert any("240,000" in w for w in r.warnings)


def test_clean_profile_has_no_mismatch_and_high_confidence():
    r = run("max")
    assert not r.mismatch and not r.provisional and r.confidence == "High" and r.data_gaps == []


def test_reliability_flags():
    assert run("mid", risk_understanding="No, I need an explanation").provisional
    assert run("mid", understands_update="I would like clarification").provisional
    assert "ESTIMATED_ANSWERS" in run("mid", best_knowledge="No — some answers are estimates").codes


def test_inconsistent_cashflow_flag():
    r = run("mid", monthly_income=30_000.0, essential_expenses=28_000.0, monthly_contribution=10_000.0)
    assert "INCONSISTENT_CASHFLOW" in r.codes


# ------------------------------------------------------------------ missing data
def test_not_sure_is_excluded_not_zero():
    r = run("mid", tolerable_decline="Not sure")
    assert "tolerable_decline" not in r.breakdown
    assert any("tolerable" in g.lower() or "decline" in g.lower() for g in r.data_gaps)
    assert r.confidence in ("Medium", "High")


def test_many_gaps_lower_confidence():
    r = run("mid", tolerable_decline="Not sure", insurance="Not sure / not applicable", emi_share="Not applicable / unsure")
    assert r.data_gaps and r.confidence != "High"


def test_next_review_is_dated_and_sooner_when_fragile():
    assert run("max").review_months == 12
    assert run("min").review_months == 6 and run("min").next_review > date.today()


# ------------------------------------------------------------------ monotonic behaviour and explanations
def _extreme_labels(q):
    scored = {k: v for k, v in q.options.items() if v is not None}
    return min(scored, key=scored.get), max(scored, key=scored.get)


def test_more_cautious_answer_never_raises_scores():
    base = uniform_answers("mid")
    r0 = assess(InvestorInputs(base))
    for q in ALL_QUESTIONS:
        if q.kind != "single" or q.dimension not in ("capacity", "tolerance"):
            continue
        worst, _ = _extreme_labels(q)
        r = assess(InvestorInputs(dict(base, **{q.key: worst})))
        assert r.overall <= r0.overall + 1e-9, q.key
        if q.dimension == "capacity":
            assert r.capacity <= r0.capacity + 1e-9, q.key
        else:
            assert r.tolerance <= r0.tolerance + 1e-9, q.key


def test_context_answers_do_not_change_scores():
    r0 = run("mid")
    for key, alt in (("age", "Above 55"), ("employment", "Freelancer / gig worker"), ("lifestyle", "I prioritize experiences and lifestyle spending")):
        q = [x for x in ALL_QUESTIONS if x.key == key][0]
        if alt not in q.options:
            alt = [o for o in q.options if o != r0_answer(key)][0]
        r = run("mid", **{key: alt})
        assert (r.capacity, r.tolerance) == (r0.capacity, r0.tolerance), key


def r0_answer(key):
    return uniform_answers("mid")[key]


def test_explanations_present_for_every_dimension_and_rule():
    r = run("mid")
    assert set(r.explanations) == {"tolerance", "capacity", "required", "overall"}
    assert "LOWER" in r.rule and "not averaged" in r.rule


def test_deterministic():
    a, b = run("mid"), run("mid")
    assert (a.capacity, a.tolerance, a.required, a.codes) == (b.capacity, b.tolerance, b.required, b.codes)


def test_scores_in_range():
    for mode in ("min", "mid", "max"):
        r = run(mode)
        for s in (r.capacity, r.tolerance, r.required, r.overall):
            assert 0 <= s <= 100
