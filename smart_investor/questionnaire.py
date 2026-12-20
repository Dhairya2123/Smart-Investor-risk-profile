"""The 49-question Smart Investor questionnaire, version 2.0 (data-driven), plus validation.

Mirrors 'Smart_Investor_Risk_Profile_Updated_Investor_Questionnaire.pdf'. Every question is data, so the scoring blueprint can be audited and
tested. Question kinds:

  single  - pick one option (option value = 0-100 score, or None if the answer is context only / not scored)
  multi   - pick several (scored only when `scorer` is set: 'pressure' or 'breadth')
  number  - rupee amount
  text    - free text (context only)

Dimensions: capacity, tolerance (scored); goal (feeds the goal model); context / review (never scored).
Missing data is never scored as zero: an option such as "Prefer not to disclose" or "Not sure" is listed in the question's `gaps`, scores None,
is excluded from the weighted average and is reported as a data gap that lowers the result's confidence.
Per the questionnaire's safeguards, age is NOT used to infer risk, and spending style is context only.

The numeric 'system' fields (goal amount, earmarked assets, contribution, exact target years, exact expenses and income) are the questionnaire's
"Data to capture separately" (section J). They are asked in section 7 and numbered S1-S6.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

QUESTIONNAIRE_VERSION = "2.0"

SECTIONS = {
    1: ("Basic investor information", "A few basics about you and your household. Age alone is never used to decide your risk profile."),
    2: ("Lifestyle, cash flow and financial commitments", "Answer based on your current circumstances, not what you think an ideal investor should answer. "
                                                         "Approximate figures are fine."),
    3: ("Assets, liabilities and investable resources", "What you own and owe, and how much of it you are considering investing."),
    4: ("Goals and investment horizon", "What the money is for, and when you will need it."),
    5: ("Risk tolerance: emotional willingness to take risk", "These questions assess your comfort with uncertainty and temporary losses. "
                                                              "Answer according to how you would genuinely react."),
    6: ("Risk capacity: financial ability to absorb losses", "Capacity is not the same as willingness. You may feel comfortable taking risk but lack the "
                                                              "financial resources or time to recover from losses."),
    7: ("Risk required: return needed to meet your goals", "This tests goal feasibility. It does not encourage extra risk: if the required return is too "
                                                            "high, the tool shows contributions, timing and goal size first."),
    8: ("Mutual-fund experience and preferences", "Experience helps understanding of risk but does not prove you can afford risk."),
    9: ("Final confirmation and review", "Please check your answers before calculating."),
}


@dataclass(frozen=True)
class Question:
    num: int
    key: str
    label: str            # short name used in explanations
    text: str
    section: int
    kind: str             # single | multi | number | text
    dimension: str        # capacity | tolerance | goal | context | review
    options: dict = field(default_factory=dict)
    weight: float = 1.0
    scorer: str = ""      # "" | "pressure" | "breadth" (multi questions only)
    required: bool = True
    help: str = ""
    gaps: tuple = ()      # option labels that mean "information not available" (data gap, never scored as zero)

    @property
    def scored(self) -> bool:
        return self.dimension in ("capacity", "tolerance") and self.kind in ("single", "multi")

    @property
    def display_num(self) -> str:
        return str(self.num) if self.num <= 49 else f"S{self.num - 49}"


def _q(num, key, label, text, section, kind, dim, options=None, weight=1.0, scorer="", required=True, help="", gaps=()):
    return Question(num, key, label, text, section, kind, dim, options or {}, weight, scorer, required, help, tuple(gaps))


def _ctx(*labels):
    """Context-only options (not scored)."""
    return {l: None for l in labels}


NONE_EXPECTED = "None expected"
NO_MAJOR = NONE_EXPECTED            # backwards-compatible name used by the validation of the near-term expenses question
NOT_SURE = "Not sure"
PREFER_NOT = "Prefer not to disclose"

ALL_QUESTIONS: list[Question] = [
    # ------------------------------------------------------------------ A. Basic investor information
    _q(1, "age", "Age group", "Age group", 1, "single", "context",
       _ctx("Below 25", "25–34", "35–44", "45–54", "55–60", "Above 60"), help="Context only. Age alone does not set your risk profile."),
    _q(2, "family", "Family situation", "Current family/dependant situation", 1, "single", "capacity",
       {"Single, no financial dependants": 90, "Married/partner, no dependants": 80, "1–2 financial dependants": 55,
        "3 or more financial dependants": 30, "Retired / financially supporting family": 40}, 1.0),
    _q(3, "employment", "Employment", "Employment / income source", 1, "single", "context",
       _ctx("Salaried — permanent", "Salaried — contract / variable", "Self-employed / business owner", "Professional / freelancer",
            "Retired / pension", "Other / currently no regular income")),
    _q(4, "income_stability", "Income stability", "How stable is your household income?", 1, "single", "capacity",
       {"Very stable; predictable each month": 95, "Mostly stable with occasional variation": 70, "Variable / seasonal": 35,
        "Uncertain or recently disrupted": 10}, 0.8),
    _q(5, "decision_maker", "Decision maker", "Who makes the investment decisions?", 1, "single", "context",
       _ctx("I decide independently", "I decide jointly with spouse/family", "A family member/adviser leads the decision", "Other")),
    # ------------------------------------------------------------------ B. Lifestyle, cash flow and commitments
    _q(6, "income_band", "Monthly income", "Approximate monthly household take-home income", 2, "single", "context",
       _ctx("Below ₹25,000", "₹25,000–₹50,000", "₹50,001–₹1,00,000", "₹1,00,001–₹2,00,000", "₹2,00,001–₹5,00,000", "Above ₹5,00,000",
            "Prefer not to disclose"), gaps=("Prefer not to disclose",)),
    _q(7, "expense_band", "Monthly expenses", "Approximate monthly household expenses (excluding investments)", 2, "single", "context",
       _ctx("Below ₹15,000", "₹15,000–₹30,000", "₹30,001–₹60,000", "₹60,001–₹1,00,000", "Above ₹1,00,000", "Not sure"), gaps=("Not sure",)),
    _q(8, "predictable_surplus", "Predictable surplus", "How much of your income is predictable after essential expenses?", 2, "single", "capacity",
       {"More than 40%": 95, "26–40%": 75, "11–25%": 50, "1–10%": 25, "No consistent surplus": 5}, 0.9),
    _q(9, "emergency_fund", "Emergency fund", "How many months of essential expenses are covered by readily accessible emergency savings?",
       2, "single", "capacity",
       {"Less than 1 month": 5, "1–3 months": 25, "3–6 months": 55, "6–12 months": 85, "More than 12 months": 100,
        "No separate emergency savings": 0}, 1.5),
    _q(10, "expected_expenses", "Major expenses (3 yrs)", "Do you expect a major expense in the next 3 years? Select all that apply.", 2, "multi", "capacity",
       {"Education": 1, "Marriage / family event": 1, "Home purchase / renovation": 1, "Vehicle purchase": 0.5, "Medical / family care": 1,
        "Business expense": 1, NONE_EXPECTED: 0, "Other": 0.5}, 0.8, scorer="pressure"),
    _q(11, "income_reduction", "Income that could reduce", "How much of your current income could reduce without serious disruption?", 2, "single", "capacity",
       {"No reduction expected": 90, "Up to 10%": 70, "11–25%": 45, "26–50%": 25, "More than 50% / income may stop": 10}, 0.8,
       help="Pick the largest fall in income you think is realistic over the next few years."),
    _q(12, "lifestyle", "Lifestyle spending", "How would you describe your lifestyle spending?", 2, "single", "context",
       _ctx("Mostly essential and predictable", "Balanced; some discretionary spending", "High discretionary spending",
            "Seasonal or irregular large expenses"), help="Context only. Spending style is not used to infer risk preference."),
    # ------------------------------------------------------------------ C. Assets, liabilities, investable resources
    _q(13, "loans", "Outstanding loans", "Approximate total outstanding loans (home, personal, vehicle, education, etc.)", 3, "single", "context",
       _ctx("No outstanding loans", "Below ₹2 lakh", "₹2–10 lakh", "₹10–25 lakh", "₹25–50 lakh", "Above ₹50 lakh", PREFER_NOT), gaps=(PREFER_NOT,)),
    _q(14, "emi_share", "EMI share of income", "Approximate monthly EMI / debt repayment as a share of household take-home income", 3, "single", "capacity",
       {"0%": 100, "Below 10%": 85, "10–20%": 60, "21–30%": 40, "31–40%": 20, "Above 40%": 5, "Not applicable / unsure": None}, 1.3,
       gaps=("Not applicable / unsure",)),
    _q(15, "assets_held", "Assets held", "Which assets do you currently hold? Select all that apply.", 3, "multi", "context",
       _ctx("Savings / fixed deposits / recurring deposits", "EPF / PPF / NPS", "Mutual funds", "Direct shares / ETFs", "Gold / property",
            "Business ownership", "Insurance with investment value", "Other"), required=False),
    _q(16, "financial_investments", "Total financial investments", "Approximate total financial investments (excluding primary residence)", 3, "single", "capacity",
       {"Below ₹1 lakh": 10, "₹1–5 lakh": 30, "₹5–15 lakh": 55, "₹15–50 lakh": 80, "₹50 lakh–₹1 crore": 90, "Above ₹1 crore": 100, PREFER_NOT: None}, 0.6,
       gaps=(PREFER_NOT,)),
    _q(17, "asset_share", "Share of financial assets invested", "What percentage of your total financial assets are you considering investing in mutual funds now?",
       3, "single", "capacity",
       {"Below 10%": 100, "10–25%": 85, "26–50%": 60, "51–75%": 30, "Above 75%": 10, NOT_SURE: None}, 1.0, gaps=(NOT_SURE,)),
    _q(18, "essential_withdrawal", "Withdrawal for essentials", "Will you need to withdraw any part of this investment to meet essential expenses?",
       3, "single", "capacity",
       {"No": 100, "Possibly, within 1 year": 5, "Possibly, within 1–3 years": 25, "Yes, within 3–5 years": 50, NOT_SURE: None}, 1.3, gaps=(NOT_SURE,)),
    # ------------------------------------------------------------------ D. Goals and investment horizon
    _q(19, "purposes", "Purpose of investing", "What is the primary purpose of investing? Select all that apply.", 4, "multi", "context",
       _ctx("Emergency / short-term reserve", "Education", "Home purchase", "Retirement", "Wealth creation", "Regular income",
            "Travel / lifestyle goal", "Children / family goal", "Other")),
    _q(20, "goal_horizon", "Time until first need", "When will you first need a significant portion of this investment?", 4, "single", "goal",
       _ctx("Within 1 year", "1–3 years", "3–5 years", "5–7 years", "7–10 years", "More than 10 years")),
    _q(21, "untouched", "Can stay invested", "Can you keep this investment untouched if markets fall?", 4, "single", "capacity",
       {"No, I may need the money": 5, "Possibly for 1–2 years": 25, "Yes, for 3–5 years": 55, "Yes, for 5–10 years": 85,
        "Yes, for more than 10 years": 100}, 1.2),
    _q(22, "target_known", "Target amount and date", "Do you have a target amount and date for your main goal?", 4, "single", "context",
       _ctx("Yes, both amount and date are known", "I know the date but not the amount", "I know the amount but not the date", "No defined target yet")),
    _q(23, "goal_flexibility", "Goal flexibility", "How flexible is your goal?", 4, "single", "goal",
       _ctx("Cannot change amount or date", "Small changes possible", "Can delay the date", "Can reduce the target amount", "Highly flexible")),
    _q(24, "shortfall_preference", "Preferred fix if underfunded", "If your goal is underfunded, which adjustment would you consider first?", 4, "single", "goal",
       _ctx("Increase monthly contribution", "Extend the time horizon", "Reduce the goal amount", "Use other savings / income sources",
            "Take more investment risk", "Need help evaluating options")),
    # ------------------------------------------------------------------ E. Risk tolerance
    _q(25, "reaction_10pct", "Reaction to a 10% fall", "If your mutual-fund portfolio fell by 10% over a short period, what would you most likely do?",
       5, "single", "tolerance",
       {"Sell most investments to prevent further loss": 0, "Sell some investments": 25, "Wait and monitor": 55,
        "Continue the planned SIP / investment": 80, "Invest more if my financial situation allows": 100}, 1.5),
    _q(26, "reaction_5_to_4_lakh", "Feeling about ₹5L→₹4L", "If a ₹5,00,000 investment temporarily fell to ₹4,00,000, how would you feel?", 5, "single", "tolerance",
       {"Extremely uncomfortable; loss is unacceptable": 0, "Very uncomfortable": 25, "Concerned but can tolerate it": 55,
        "Comfortable if the goal and horizon remain unchanged": 80, "I understand this can happen and can tolerate it": 95}, 1.5),
    _q(27, "return_attitude", "Attitude to returns", "Which statement best describes your attitude to investment returns?", 5, "single", "tolerance",
       {"I prefer stability, even if returns are lower": 10, "I prefer modest growth with limited fluctuations": 35,
        "I accept some fluctuations for higher long-term growth": 65, "I accept significant fluctuations for potentially higher growth": 95}, 1.2),
    _q(28, "underperformance", "Reaction to 2 years of underperformance", "How would you react if your portfolio underperformed its benchmark for 2 years?",
       5, "single", "tolerance",
       {"Exit immediately": 5, "Switch to a recent top performer": 20, "Review the reason and consider changes": 55,
        "Stay invested if the original thesis and goal remain valid": 85}, 1.0),
    _q(29, "past_correction", "Behaviour in a past correction", "Have you previously invested through a market correction?", 5, "single", "tolerance",
       {"No prior experience": None, "Yes, and I sold due to fear": 10, "Yes, and I stopped new investments": 35, "Yes, and I stayed invested": 75,
        "Yes, and I invested more after reviewing my finances": 95}, 1.2,
       help="Past behaviour is weighted above stated attitudes. 'No prior experience' is not scored."),
    _q(30, "tolerable_decline", "Tolerable temporary decline", "Which temporary portfolio decline could you realistically tolerate without changing your plan?",
       5, "single", "tolerance",
       {"Up to 5%": 5, "6–10%": 30, "11–15%": 50, "16–20%": 70, "21–30%": 90, "More than 30%": 100, NOT_SURE: None}, 1.6, gaps=(NOT_SURE,)),
    _q(31, "check_frequency", "Portfolio-checking habit", "How often do you check your investment value?", 5, "single", "tolerance",
       {"Several times a day": 10, "Daily": 30, "Weekly": 60, "Monthly": 85, "Quarterly or less": 95}, 0.6),
    _q(32, "priority", "Avoid losses vs growth", "What is more important to you?", 5, "single", "tolerance",
       {"Avoiding losses": 5, "Protecting capital while earning some growth": 35, "Balancing growth and stability": 60,
        "Maximising long-term growth despite volatility": 95}, 1.2),
    # ------------------------------------------------------------------ F. Risk capacity
    _q(33, "job_security", "Income security", "How secure is your current employment / main income source?", 6, "single", "capacity",
       {"Highly secure and diversified": 100, "Reasonably secure": 75, "Some uncertainty": 45, "Highly variable / at risk": 15,
        "No current regular income": 5}, 0.9),
    _q(34, "income_gap_cover", "Cover if income stopped", "If your income stopped, how long could you meet essential expenses without selling investments?",
       6, "single", "capacity",
       {"Less than 1 month": 5, "1–3 months": 25, "3–6 months": 55, "6–12 months": 85, "More than 12 months": 100}, 1.2),
    _q(35, "committed_share", "EMIs and essentials share", "How much of your monthly household income is committed to EMIs and essential obligations?",
       6, "single", "capacity", {"Below 20%": 95, "20–35%": 70, "36–50%": 40, "Above 50%": 10, NOT_SURE: None}, 1.0, gaps=(NOT_SURE,)),
    _q(36, "known_obligation", "Known obligation for this money", "Are you likely to need this invested money for a known obligation?", 6, "single", "capacity",
       {"Yes, within 1 year": 5, "Yes, in 1–3 years": 25, "Yes, in 3–5 years": 55, "No known obligation for 5+ years": 95, NOT_SURE: None}, 1.0,
       gaps=(NOT_SURE,)),
    _q(37, "loss_impact", "Impact of a large fall", "If your investments fell substantially, would your basic lifestyle be affected?", 6, "single", "capacity",
       {"Yes, significantly": 5, "Yes, somewhat": 30, "Only discretionary spending would be affected": 70,
        "No, essential needs are funded separately": 100}, 1.5),
    _q(38, "insurance", "Insurance cover", "Do you have adequate health and life insurance for your circumstances?", 6, "single", "capacity",
       {"Yes, reviewed recently": 95, "Partially / needs review": 50, "No": 10, "Not sure / not applicable": None}, 1.0, gaps=("Not sure / not applicable",)),
    # ------------------------------------------------------------------ G. Risk required
    _q(39, "future_amount_known", "Knows the future amount", "Do you know the approximate future amount needed for your main goal?", 7, "single", "context",
       _ctx("Yes, calculated", "Rough estimate only", "No")),
    _q(40, "regular_investment", "Regular investment", "How much can you invest regularly toward this goal?", 7, "single", "context",
       _ctx("Below ₹2,000 per month", "₹2,000–₹5,000", "₹5,001–₹10,000", "₹10,001–₹25,000", "₹25,001–₹50,000", "Above ₹50,000",
            "Irregular / lump sum only", NOT_SURE), gaps=(NOT_SURE,)),
    _q(41, "plan_levers", "What could change", "If the current plan is not on track, what could you realistically change? Select all that apply.", 7, "multi", "context",
       _ctx("Increase monthly SIP", "Make periodic lump-sum investments", "Extend the goal date", "Reduce the target amount", "Use other assets / income",
            "No flexibility"), required=False),
    _q(42, "inflation_choice", "Inflation assumption", "What annual inflation assumption would you like the planning illustration to show?", 7, "single", "goal",
       _ctx("4%", "5%", "6%", "7%", "Use the tool's disclosed planning assumption", NOT_SURE)),
    # system / advisor fields (section J of the questionnaire), asked at the end of section 7
    _q(50, "goal_amount", "Goal amount", "Goal amount, in today's money (₹)", 7, "number", "goal", help="Required to calculate the return your goal needs."),
    _q(51, "invested", "Already earmarked", "Amount already invested or set aside for this goal (₹; enter 0 if none)", 7, "number", "goal"),
    _q(52, "monthly_contribution", "Monthly contribution", "Amount you will invest each month toward this goal (₹; enter 0 if none)", 7, "number", "goal"),
    _q(53, "goal_years", "Exact goal horizon", "Exact years to the goal (optional; leave empty to use the time band chosen in question 20)", 7, "number", "goal",
       required=False),
    _q(54, "essential_expenses", "Essential expenses (exact)", "Exact monthly essential expenses (₹, optional; improves the emergency-fund readings)", 7, "number", "context",
       required=False),
    _q(55, "monthly_income", "Take-home income (exact)", "Exact monthly household take-home income (₹, optional)", 7, "number", "context", required=False),
    _q(56, "goal_basis", "Goal amount basis", "Is the goal amount in today's money, or a fixed future amount?", 7, "single", "goal",
       _ctx("In today's money (rises with inflation)", "A fixed future amount")),
    # ------------------------------------------------------------------ H. Mutual-fund experience and preferences
    _q(43, "mf_years", "Mutual-fund experience", "How long have you invested in mutual funds?", 8, "single", "tolerance",
       {"No experience": 10, "Less than 1 year": 25, "1–3 years": 50, "3–5 years": 70, "More than 5 years": 90}, 0.5),
    _q(44, "categories_used", "Categories used", "Which mutual-fund categories have you used? Select all that apply.", 8, "multi", "tolerance",
       {"Overnight / liquid / money market": None, "Short / medium / long duration debt": None, "Large cap / index": None, "Flexi cap / multi cap": None,
        "Mid cap / small cap": None, "Hybrid / balanced advantage": None, "ELSS": None, "Gold / international": None, "None": None},
       0.4, scorer="breadth", required=False),
    _q(45, "risk_understanding", "Understands fund risk", "Do you understand that mutual-fund values can fall and returns are not guaranteed?", 8, "single", "context",
       _ctx("Yes, clearly", "Somewhat", "No, I need an explanation")),
    _q(46, "preferences", "Preferences or restrictions", "Do you have any preferences or restrictions?", 8, "multi", "context",
       _ctx("Prefer passive/index funds", "Prefer active funds", "Avoid certain sectors / themes", "Need liquidity within a specific period",
            "Tax or other constraints", "No specific preference", "Other"), required=False),
    # ------------------------------------------------------------------ I. Final confirmation and review
    _q(47, "best_knowledge", "Answers given to best of knowledge", "Have you provided information to the best of your knowledge?", 9, "single", "review",
       _ctx("Yes", "No — some answers are estimates")),
    _q(48, "other_information", "Other information", "Would you like to add any important information about your financial situation or goals?",
       9, "text", "review", required=False),
    _q(49, "understands_update", "Understands the assessment may need updating",
       "Do you understand that this assessment is based on the information provided and may need updating when your circumstances change?",
       9, "single", "review", _ctx("Yes", "I would like clarification")),
]

QUESTIONS_BY_KEY: dict[str, Question] = {q.key: q for q in ALL_QUESTIONS}
CAPACITY_QUESTIONS = [q for q in ALL_QUESTIONS if q.dimension == "capacity" and q.scored]
TOLERANCE_QUESTIONS = [q for q in ALL_QUESTIONS if q.dimension == "tolerance" and q.scored]

# ------------------------------------------------------------------ lookups derived from answers
HORIZON_YEARS = {"Within 1 year": 0.75, "1–3 years": 2.0, "3–5 years": 4.0, "5–7 years": 6.0, "7–10 years": 8.5, "More than 10 years": 12.0}

# Mid-points of the 'temporary decline you could tolerate' bands (fraction of portfolio)
TOLERABLE_DECLINE = {"Up to 5%": 0.025, "6–10%": 0.08, "11–15%": 0.13, "16–20%": 0.18, "21–30%": 0.255, "More than 30%": 0.35}

# Years you say you could stay invested if markets fall (used in the liquidity note)
UNTOUCHED_YEARS = {"No, I may need the money": 0.5, "Possibly for 1–2 years": 1.5, "Yes, for 3–5 years": 4.0, "Yes, for 5–10 years": 7.5,
                   "Yes, for more than 10 years": 12.0}

# Upper bound of the take-home income band (None = open-ended / undisclosed): used only for consistency checks
INCOME_UPPER = {"Below ₹25,000": 25_000, "₹25,000–₹50,000": 50_000, "₹50,001–₹1,00,000": 100_000, "₹1,00,001–₹2,00,000": 200_000,
                "₹2,00,001–₹5,00,000": 500_000, "Above ₹5,00,000": None, PREFER_NOT: None}

# Range of each 'regular investment' band, for a consistency check against the exact contribution entered
CONTRIBUTION_RANGE = {"Below ₹2,000 per month": (0, 2_000), "₹2,000–₹5,000": (2_000, 5_000), "₹5,001–₹10,000": (5_001, 10_000),
                      "₹10,001–₹25,000": (10_001, 25_000), "₹25,001–₹50,000": (25_001, 50_000), "Above ₹50,000": (50_001, float("inf"))}

INFLATION_CHOICE = {"4%": 0.04, "5%": 0.05, "6%": 0.06, "7%": 0.07}
DEFAULT_INFLATION = 0.06


@dataclass
class GoalInputs:
    goal_amount: float                  # in today's rupees
    current_investments: float
    monthly_contribution: float
    horizon_years: float
    inflation_linked: bool = True
    inflation_rate: float = DEFAULT_INFLATION

    @property
    def effective_target(self) -> float:
        """Target in future rupees (inflated when the goal is stated in today's money)."""
        if self.inflation_linked:
            return self.goal_amount * (1 + self.inflation_rate) ** self.horizon_years
        return self.goal_amount


@dataclass
class InvestorInputs:
    answers: dict[str, Any] = field(default_factory=dict)
    inflation_rate: float | None = None             # None: taken from question 42 (default 6%)
    goal_horizon_override: float | None = None      # None: taken from S4 (exact years) or the question 20 band

    brief: bool = False

    @property
    def planning_inflation(self) -> float:
        if self.inflation_rate is not None:
            return self.inflation_rate
        return INFLATION_CHOICE.get(self.answers.get("inflation_choice"), DEFAULT_INFLATION)

    @property
    def goal(self) -> GoalInputs | None:
        a = self.answers
        try:
            years = self.goal_horizon_override or a.get("goal_years") or HORIZON_YEARS[a["goal_horizon"]]
            linked = a.get("goal_basis") != "A fixed future amount"
            return GoalInputs(float(a["goal_amount"]), float(a["invested"]), float(a["monthly_contribution"]),
                              float(years), linked, self.planning_inflation)
        except (KeyError, TypeError, ValueError):
            return None


class ValidationError(ValueError):
    pass


def data_gap_questions(answers: dict) -> list[Question]:
    """Answered questions whose chosen option means the information is not available (never scored as zero)."""
    return [q for q in ALL_QUESTIONS if q.gaps and answers.get(q.key) in q.gaps]


def missing_questions(inputs: InvestorInputs) -> list[Question]:
    """Required questions that are unanswered or invalid (for the UI progress display)."""
    from .brief import QUESTIONS
    out = []
    for q in (QUESTIONS if inputs.brief else ALL_QUESTIONS):
        if not q.required:
            continue
        v = inputs.answers.get(q.key)
        if q.kind == "single" and v not in q.options:
            out.append(q)
        elif q.kind == "multi" and not v:
            out.append(q)
        elif q.kind == "number" and v is None:
            out.append(q)
    return out


def validate(inputs: InvestorInputs) -> None:
    """Raise ValidationError with a readable message on missing or bad input."""
    miss = missing_questions(inputs)
    if miss:
        raise ValidationError("Unanswered: " + ", ".join(f"Q{q.display_num}" for q in miss) + ".")
    a = inputs.answers
    for q in ALL_QUESTIONS:
        v = a.get(q.key)
        if q.kind == "single" and v is not None and v not in q.options:
            raise ValidationError(f"Invalid option for Q{q.display_num}: {v!r}.")
        if q.kind == "multi":
            bad = [x for x in (v or []) if x not in q.options]
            if bad:
                raise ValidationError(f"Invalid option(s) for Q{q.display_num}: {bad}.")
        if q.kind == "number" and v is not None and v < 0:
            raise ValidationError(f"Q{q.display_num} cannot be negative.")
    for key, none_label in (("expected_expenses", NONE_EXPECTED), ("categories_used", "None")):
        picked = a.get(key) or []
        if none_label in picked and len(picked) > 1:
            raise ValidationError(f"Q{QUESTIONS_BY_KEY[key].display_num}: '{none_label}' cannot be combined with other choices.")
    if a["goal_amount"] <= 0:
        raise ValidationError("The goal amount must be positive." if inputs.brief else "S1: the goal amount must be positive.")
    if a["invested"] == 0 and a["monthly_contribution"] == 0:
        raise ValidationError("Enter an amount already earmarked or a monthly contribution.")
    g = inputs.goal
    if g is None or not (0.5 <= g.horizon_years <= 50):
        raise ValidationError("Goal horizon must be between 0.5 and 50 years.")
    if not (0 <= inputs.planning_inflation <= 0.20):
        raise ValidationError("Inflation assumption must be between 0% and 20%.")
