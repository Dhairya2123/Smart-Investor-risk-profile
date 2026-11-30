"""Product-level constants: methodology version and the standing disclosures reused by the app and the reports."""
from __future__ import annotations

METHODOLOGY_VERSION = "2.0"
PRODUCT_NAME = "Smart Investor Risk Profile"

DISCLOSURES = [
    "Educational decision-support tool. It is not investment advice, research or a recommendation to buy, sell or switch any scheme, and it does not execute transactions.",
    "Scores, projections and stress tests rest on stated assumptions. They are illustrative, not forecasts or guaranteed returns. Past performance does not guarantee future results.",
    "Fund categories and any example schemes are for research. Verify scheme, plan, option, expenses, exit load and riskometer against the AMC factsheet or the Scheme Information Document.",
    "The scoring thresholds and weights are hypotheses that have not been validated on real client data. Validate them and obtain professional and compliance review before any client-facing use.",
    "No SEBI approval or registration is implied. Regulatory requirements for distribution, advice, research or advertising depend on the activity actually carried out.",
    "Data may be incomplete or stale. Every table shows the source and as-of date where one is available.",
]

LIMITATIONS = [
    "NAV data alone does not contain holdings, expense ratio, riskometer or debt characteristics; these are entered by the user from factsheets.",
    "Filters inferred from scheme names (AMC, category, sector) can be wrong; the AMFI category returned with each scheme is the check.",
    "Sector and fund history describes the past. Dry periods that happened before may be shorter or longer in future.",
]

REVIEW_TRIGGER_TEXT = [
    "Income, expenses, debts or dependants change materially.",
    "The goal amount or target date changes, or contributions stop or change.",
    "Allocation drifts more than 5 percentage points from the target.",
    "A held scheme changes mandate, benchmark, riskometer, manager, expense ratio, credit quality or duration materially.",
    "At least once every 12 months.",
]
