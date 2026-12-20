"""Five-step assessment. Use original option values and weights for compatibility."""
from dataclasses import replace
from .questionnaire import QUESTIONS_BY_KEY

STEPS = {
    1: ("Your monthly finances", "Use your take-home income and include all household repayments.",
        "income_stability predictable_surplus emergency_fund emi_share committed_share"),
    2: ("Access to your money", "Consider upcoming bills and what you would do if markets fell.",
        "known_obligation essential_withdrawal untouched loss_impact insurance"),
    3: ("When markets fall", "Choose the response closest to what you would actually do.",
        "reaction_10pct reaction_5_to_4_lakh tolerable_decline underperformance return_attitude"),
    4: ("Your main goal", "Use only money set aside for this goal. Enter zero if you have no lump sum or no monthly contribution.",
        "goal_basis goal_amount goal_years invested monthly_contribution"),
    5: ("Timing and trade-offs", "The first withdrawal may come before the final goal. Review your answers below.",
        "goal_horizon goal_flexibility shortfall_preference risk_understanding best_knowledge"),
}
OPTIONAL = {1: "monthly_income essential_expenses", 4: "purposes inflation_choice"}
LABELS = {
    "goal_amount": "How much money will you need for this goal (INR)?",
    "goal_years": "How many years until your goal date?",
    "invested": "How much have you already set aside (INR)?",
    "monthly_contribution": "How much can you add each month (INR)?",
    "goal_horizon": "When will you first need a substantial withdrawal from this investment?",
    "inflation_choice": "Inflation for amounts in today's money (default 6% a year)",
}
SECTIONS = {i: (title, help_text) for i, (title, help_text, _) in STEPS.items()}
QUESTIONS = []
for step, (_, _, keys) in STEPS.items():
    for key in keys.split():
        q = QUESTIONS_BY_KEY[key]
        QUESTIONS.append(replace(q, section=step, num=len(QUESTIONS)+1, required=True, text=LABELS.get(key, q.text)))
for step, keys in OPTIONAL.items():
    for key in keys.split():
        q = QUESTIONS_BY_KEY[key]
        QUESTIONS.append(replace(q, section=step, num=len(QUESTIONS)+1, required=False, text=LABELS.get(key, q.text)))
