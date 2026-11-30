import pytest

from smart_investor.questionnaire import (ALL_QUESTIONS, CAPACITY_QUESTIONS, QUESTIONS_BY_KEY, SECTIONS, TOLERANCE_QUESTIONS,
                                          GoalInputs, InvestorInputs, ValidationError, data_gap_questions, missing_questions, validate)
from smart_investor.samples import PERSONAS_FULL, uniform_answers, with_overrides


def test_has_49_numbered_questions_plus_seven_system_fields():
    numbered = [q for q in ALL_QUESTIONS if q.num <= 49]
    assert sorted(q.num for q in numbered) == list(range(1, 50))
    assert [q.display_num for q in ALL_QUESTIONS if q.num >= 50] == [f"S{i}" for i in range(1, 8)]
    assert len({q.key for q in ALL_QUESTIONS}) == len(ALL_QUESTIONS) == 56
    assert set(q.section for q in ALL_QUESTIONS) == set(SECTIONS) == set(range(1, 10))


def test_scored_questions_are_in_expected_sections():
    assert {q.section for q in TOLERANCE_QUESTIONS} <= {5, 8}
    assert len(CAPACITY_QUESTIONS) >= 15 and len(TOLERANCE_QUESTIONS) >= 9


def test_option_scores_within_range_and_options_present():
    for q in ALL_QUESTIONS:
        if q.kind in ("single", "multi") and q.dimension != "context":
            assert len(q.options) >= 2, q.key
        for s in q.options.values():
            assert s is None or 0 <= s <= 100 or q.scorer == "pressure", q.key


def test_context_questions_are_never_scored():
    # age, employment, lifestyle style and housing must not feed risk scores (questionnaire safety notes)
    for key in ("age", "employment", "income_band", "lifestyle", "loans", "assets_held"):
        assert not QUESTIONS_BY_KEY[key].scored, key


def test_uniform_answers_validate():
    for mode in ("min", "mid", "max"):
        validate(InvestorInputs(uniform_answers(mode)))


def test_missing_questions_reports_unanswered():
    a = uniform_answers("mid")
    a["emergency_fund"] = None
    a["goal_amount"] = None
    miss = {q.key for q in missing_questions(InvestorInputs(a))}
    assert miss == {"emergency_fund", "goal_amount"}
    with pytest.raises(ValidationError, match="Q9"):
        validate(InvestorInputs(a))


def test_optional_questions_may_be_blank():
    a = uniform_answers("mid")
    a["essential_expenses"] = None
    assert not missing_questions(InvestorInputs(a))


def test_validation_errors():
    good = uniform_answers("mid")
    with pytest.raises(ValidationError):
        validate(InvestorInputs(with_overrides(good, goal_amount=-5)))
    with pytest.raises(ValidationError, match="S1"):
        validate(InvestorInputs(with_overrides(good, goal_amount=0)))
    with pytest.raises(ValidationError):
        validate(InvestorInputs(with_overrides(good, invested=0, monthly_contribution=0)))
    with pytest.raises(ValidationError):
        validate(InvestorInputs(dict(good, emergency_fund="nonsense")))
    with pytest.raises(ValidationError):
        validate(InvestorInputs(good, goal_horizon_override=100))
    with pytest.raises(ValidationError):
        validate(InvestorInputs(good, inflation_rate=0.5))


def test_goal_effective_target_inflation():
    g = GoalInputs(1_000_000, 0, 10_000, 10, inflation_linked=True, inflation_rate=0.06)
    assert g.effective_target == pytest.approx(1_000_000 * 1.06 ** 10)
    assert GoalInputs(1_000_000, 0, 10_000, 10, inflation_linked=False).effective_target == 1_000_000


def test_goal_horizon_override():
    a = uniform_answers("mid")
    assert InvestorInputs(a, goal_horizon_override=6.5).goal.horizon_years == 6.5


def test_data_gap_questions_listed():
    a = with_overrides(uniform_answers("mid"), tolerable_decline="Not sure")
    assert [q.key for q in data_gap_questions(a)] == ["tolerable_decline"]


def test_personas_are_complete():
    for name, ans in PERSONAS_FULL.items():
        assert not missing_questions(InvestorInputs(ans)), name
