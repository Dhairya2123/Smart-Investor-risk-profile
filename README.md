# Smart Investor Risk Profile | Luxury Banking

Extract the entire ZIP. From the directory containing app.py run the following commands.

    python -m pip install -r requirements.txt
    python -m streamlit run app.py

ReportLab is needed for PDF downloads. For tests also install requirements-dev.txt and run python -m pytest.

## Fund Directory

Open Fund Directory without completing a profile or start Risk Assessment to filter by profile category.

- Browse the full [AMFI NAV report](https://www.amfiindia.com/net-asset-value/nav-download). Check individual NAV dates. The app caches reports for one hour and offers manual refresh. If downloads fail it tries the last cached AMFI snapshot or a list from MFapi without NAVs.
- To use the directory offline, download the Complete NAV Report from AMFI as text and upload it in Fund Directory. No fund data is bundled.
- Choose schemes for Fund Comparison or the scorecard. [MFapi](https://www.mfapi.in/) provides histories by scheme code, cached for six hours. The MFapi scheme directory cache lasts a day. Alternatively upload CSVs with date and nav columns, one per fund, with dates in DD-MM-YYYY format.
- Verify the code, plan, category and latest date. NAV changes omit cash distributions. Plan, option and category keyword filters may be inaccurate. Clear filters to see all schemes. Check availability and costs with each AMC. Holdings, AUM and expenses require additional factsheet data.
- Portfolio projections and stress scenarios use planning assumptions. No orders are placed. The app does not provide investment advice.

## Short assessment

The app requires 25 answers across five steps. Net income, essential expenses, goal purpose and inflation are optional. Inflation defaults to 6% for goals in today's money. Download drafts to resume. Older drafts restore matching fields. Supply the exact goal years if missing.

The original question bank and scoring documents remain for reference. smart_investor/brief.py defines the active form. Only selected questions contribute to scores. All hard caps remain. With fully scored answers the short form covers about 65% of capacity weight and 64% of tolerance weight. Confidence is capped at Medium. The two versions may produce different scores and have not been validated for personalised advice.

Local data includes market caches and saved reports. Protect downloaded drafts and the data directory. The project archive omits runtime data.

## Reports and analysis

Reports includes PDF, Markdown and Power BI exports. MF Research includes categories, sector drawdowns, scorecards and data quality. Portfolio Builder provides allocation scenarios and overlap from uploaded holdings. Guide & Settings controls the colour palette.

## Structure

| File | Purpose |
|---|---|
| `smart_investor/questionnaire.py` | The 49 questions as data, options, scores, weights, validation |
| `smart_investor/risk_engine.py` | Scoring, caps, conflict rule, profile, warnings, explanations |
| `smart_investor/goal.py` | Goal feasibility and alternatives (needed contribution, years, achievable target) |
| `smart_investor/allocation.py`, `crash.py` | Allocation bands, projections, crash simulator, goal impact |
| `smart_investor/funds_catalog.py` | Profile to SEBI fund-category mapping and example schemes |
| `smart_investor/fund_analytics.py`, `data_loader.py` | Fund metrics and NAV loading |
| `smart_investor/report.py`, `export.py`, `persistence.py` | Report, Power BI bundle, optional SQLite history |
| `smart_investor/samples.py` | Fictional example investors (also used by tests) |
| `docs/METHODOLOGY.md` | Why every rule, weight and threshold exists, and the limitations |
| `docs/QUESTION_SCORING.md` | Every question's options, scores and weights (generated from the code) |
| `docs/FUND_MAPPING.md` | Which fund categories fit which profile (generated from the code) |
| `scripts/generate_docs.py` | Regenerates the two generated docs after you change scores or mappings |
| `schema.sql` | PostgreSQL version of the history tables |

## How scoring works (short version)

- **Tolerance** (Section 3 + small experience weight) and **capacity** (financial questions + time horizon, with hard caps for no emergency fund,
  heavy debt, severe loss impact, forced withdrawals and short horizons) are scored 0-100.
- **Required risk** is *calculated* from the goal (target, inflation, current investment, monthly amount, horizon), never guessed.
- **Overall profile = the lower of the capacity-based and tolerance-based profile.** Scores are not averaged, high tolerance cannot override low capacity,
  and the required risk never raises the profile; it only raises a mismatch warning and suggests alternatives.
- Age, occupation, income band, housing and spending style are context only and are not scored.

Change any weight or threshold in `questionnaire.py` / `risk_engine.py`, then run `pytest` and `python scripts/generate_docs.py`.

## Fund categories by profile

| Profile | Equity range | Main categories to research |
|---|---|---|
| Conservative | 10-25% | Short duration, Banking & PSU, Corporate bond, Liquid, small Nifty 50 index fund |
| Moderately Conservative | 25-45% | Nifty 50 index, Flexi cap, Short duration, Corporate bond, Gilt, Liquid |
| Moderate | 45-60% | Nifty 50 index, Flexi cap, Large & mid cap, a little Mid cap, Short duration, Corporate bond, Gilt |
| Moderately Aggressive | 60-80% | Nifty 50 index, Flexi cap, Large & mid cap, Mid cap, Corporate bond, Short duration |
| Aggressive | 80-95% | Nifty 50 index, Flexi cap, Mid cap, Small cap, plus Corporate bond / Short duration |

Details, example schemes and a shortlisting checklist are in `docs/FUND_MAPPING.md`. These are **categories and examples to research, not recommendations**;
names may be outdated, so verify on the AMC factsheet, AMFI or the app's live comparison tab.

