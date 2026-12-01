from datetime import date

import numpy as np
import pandas as pd
import pytest

from smart_investor import category_metrics as cm
from smart_investor import data_loader as dl
from smart_investor import data_quality as dq
from smart_investor import eligibility as el
from smart_investor import finance as fin
from smart_investor import fund_scoring as fs
from smart_investor import monitoring as mon
from smart_investor import overlap as ov
from smart_investor.allocation import Allocation, DEFAULT_ASSUMPTIONS, allocation_for
from smart_investor.goal import assess_goal
from smart_investor.questionnaire import InvestorInputs
from smart_investor.risk_engine import assess
from smart_investor.samples import PERSONAS_FULL, with_overrides
from smart_investor.suitability import STATUSES, assess_suitability


def series(vals, start="2020-01-01"):
    return pd.Series(vals, index=pd.bdate_range(start, periods=len(vals)), dtype=float)


# ---------------------------------------------------------------- finance
def test_xirr_hand_checked():
    assert fin.xirr([(date(2021, 1, 1), -1000), (date(2022, 1, 1), 1100)]) == pytest.approx(0.10, abs=1e-6)
    # -100 now, -100 after 1y, +231 after 2y  ->  exactly 10%
    assert fin.xirr([(date(2021, 1, 1), -100), (date(2022, 1, 1), -100), (date(2023, 1, 1), 231)]) == pytest.approx(0.10, abs=1e-6)
    assert fin.xirr([(date(2021, 1, 1), -100), (date(2022, 1, 1), 90)]) == pytest.approx(-0.10, abs=1e-6)


def test_xirr_errors_and_cagr():
    for bad in ([(date(2021, 1, 1), -1)], [(date(2021, 1, 1), -1), (date(2022, 1, 1), -1)], [(date(2021, 1, 1), -1), (date(2021, 1, 1), 2)]):
        with pytest.raises(ValueError):
            fin.xirr(bad)
    assert fin.cagr(100, 200, 10) == pytest.approx(2 ** 0.1 - 1)
    with pytest.raises(ValueError):
        fin.cagr(0, 10, 5)


def test_ratios():
    assert fin.savings_ratio(20_000, 80_000) == 0.25
    assert fin.emergency_cover(300_000, 50_000) == 6
    assert fin.debt_service_ratio(16_000, 80_000) == 0.2
    assert fin.liquidity_gap(500_000, 350_000) == 150_000 and fin.liquidity_gap(100, 350) < 0
    assert np.isnan(fin.savings_ratio(1, 0))


def test_health_snapshot_statuses():
    strong = {"emergency_fund": "6–12 months", "emi_share": "0%", "predictable_surplus": "More than 40%", "known_obligation": "No known obligation for 5+ years",
              "essential_withdrawal": "No"}
    rows = {r["indicator"]: r["status"] for r in fin.health_snapshot(strong)}
    assert rows["Emergency cover"] == "Strong" and rows["Debt service ratio"] == "Strong" and rows["Savings ratio"] == "Strong"
    weak = {"emergency_fund": "No separate emergency savings", "emi_share": "Above 40%", "predictable_surplus": "No consistent surplus",
            "known_obligation": "Yes, within 1 year", "essential_withdrawal": "Possibly, within 1 year"}
    rows = {r["indicator"]: r["status"] for r in fin.health_snapshot(weak)}
    assert set(rows.values()) == {"Watch"}
    # dependants raise the emergency target
    r = fin.health_snapshot({"emergency_fund": "3–6 months", "family": "3 or more financial dependants"})[0]
    assert "target ~9" in r["display"] and r["status"] == "Adequate"
    assert fin.health_snapshot({}) == []


# ---------------------------------------------------------------- suitability
def _result(overrides=None):
    base = next(iter(PERSONAS_FULL.values()))
    ans = with_overrides(base, **overrides) if overrides else base
    risk = assess(InvestorInputs(ans))
    alloc = allocation_for(risk.profile, risk.liquidity_horizon)
    feas = assess_goal(risk, alloc, DEFAULT_ASSUMPTIONS, ans.get("shortfall_preference"))
    return risk, feas


def test_suitability_statuses_valid_and_shortfall_never_raises_risk():
    risk, feas = _result()
    s = assess_suitability(risk, feas)
    assert s.status in STATUSES and s.headline
    big_risk, big_feas = _result({"goal_amount": 35_000_000})
    s2 = assess_suitability(big_risk, big_feas)
    assert s2.status == "Goal shortfall" and s2.actions
    assert big_risk.overall <= min(big_risk.capacity, big_risk.tolerance) + 1e-9      # gap was NOT closed by raising risk


# ---------------------------------------------------------------- category metrics
def test_downside_metrics():
    up = series(100 * 1.001 ** np.arange(400))
    assert cm.downside_deviation(up, 0.0) == 0
    assert np.isnan(cm.sortino(up))
    rng = np.random.default_rng(1)
    wob = series(100 * np.cumprod(1 + rng.normal(0.0004, 0.01, 800)))
    assert cm.downside_deviation(wob) > 0 and np.isfinite(cm.sortino(wob))


def test_alpha_beta_tracking():
    rng = np.random.default_rng(2)
    b_ret = rng.normal(0.0004, 0.01, 600)
    bench = series(100 * np.cumprod(1 + b_ret))
    twice = series(100 * np.cumprod(1 + 2 * b_ret))
    a, b = cm.alpha_beta(twice, bench)
    assert b == pytest.approx(2.0, abs=1e-6)
    assert cm.tracking_error(bench, bench) == pytest.approx(0, abs=1e-12) and cm.tracking_difference(bench, bench) == pytest.approx(0, abs=1e-12)
    lag = series(100 * np.cumprod(1 + b_ret - 0.0001))
    assert cm.tracking_difference(lag, bench) < 0 and cm.tracking_error(lag, bench) < 1e-9
    assert np.isnan(cm.alpha_beta(bench.iloc[:20], bench.iloc[:20])[0])


def test_rate_shock_and_debt_table():
    assert cm.rate_shock_impact(5, 100) == pytest.approx(-0.05)
    assert cm.rate_shock_impact(5, -100) == pytest.approx(0.05)
    assert cm.rate_shock_impact(5, 100, convexity=40) == pytest.approx(-0.05 + 0.5 * 40 * 0.01 ** 2)
    t = cm.debt_stress_table(2.0, credit_share_exposed=0.5)
    assert len(t) == 8 and t.loc[t["Scenario"] == "Yields +100 bp", "Approx. price change"].iloc[0] == pytest.approx(-0.02)
    assert t.loc[t["Scenario"].str.startswith("Credit spreads +100"), "Approx. price change"].iloc[0] == pytest.approx(-0.01)


# ---------------------------------------------------------------- data quality
def test_nav_checks():
    today = date(2025, 12, 31)
    idx = pd.bdate_range(end="2025-12-31", periods=600)
    good = pd.Series(np.linspace(100, 150, 600), index=idx)
    assert dq.check_nav("good", good, today) == []
    stale = good.iloc[:-30]
    assert any(i.code == "stale" and i.severity == "error" for i in dq.check_nav("s", stale, today))
    dup = pd.concat([good, good.iloc[[5]]])
    assert any(i.code == "duplicate_dates" for i in dq.check_nav("d", dup, today))
    jump = good.copy(); jump.iloc[300:] *= 1.6
    assert any(i.code == "jump" for i in dq.check_nav("j", jump, today))
    gap = good.drop(good.index[200:215])
    assert any(i.code == "missing_dates" for i in dq.check_nav("g", gap, today))
    short = good.iloc[-100:]
    assert any(i.code == "short_history" and i.severity == "error" for i in dq.check_nav("sh", short, today))
    neg = good.copy(); neg.iloc[10] = -1
    assert any(i.code == "non_positive" for i in dq.check_nav("n", neg, today))
    assert dq.check_nav("e", pd.Series(dtype=float), today)[0].code == "empty"


def test_scheme_set_checks_and_provenance():
    meta = {"A Fund": {"code": 1, "plan": "Direct", "option": "Growth"}, "a fund": {"code": 1, "plan": "Regular", "option": "IDCW"}}
    codes = {i.code for i in dq.check_scheme_set(meta)}
    assert {"duplicate_scheme", "duplicate_code", "plan_mix", "option_mix"} <= codes
    assert dq.check_scheme_set({"X": {"plan": "Direct"}, "Y": {"plan": "Direct"}}) == []
    p = dq.provenance("mfapi.in", series([1, 2, 3], "2025-12-29"))
    assert p["as_of"] == "2025-12-31" and p["source"] == "mfapi.in" and "T" in p["retrieved_at"]


# ---------------------------------------------------------------- overlap
def test_overlap_and_concentration():
    h = pd.DataFrame([("A", "X", .30, "S1"), ("A", "Y", .20, "S2"), ("B", "X", .10, "S1"), ("B", "Z", .50, "S3")],
                     columns=["scheme", "holding", "weight", "sector"])
    m = ov.pairwise_overlap(h)
    assert m.loc["A", "B"] == pytest.approx(0.10) and m.loc["A", "A"] == 1
    issuer, sector = ov.portfolio_exposure(h, {"A": 0.5, "B": 0.5})
    assert issuer.loc["X", "Portfolio exposure"] == pytest.approx(0.20) and issuer.loc["Z", "Portfolio exposure"] == pytest.approx(0.25)
    flags = ov.concentration_flags(issuer, sector, m)
    assert any("X" in f and "Issuer" in f for f in flags) and any("Z" in f for f in flags)
    assert not any("High overlap" in f for f in flags)


def test_holdings_csv_percent_and_errors():
    import io
    df = ov.parse_holdings_csv(io.StringIO("scheme,holding,weight\nA,X,60\nA,Y,30\n# comment\n"))
    assert df["weight"].sum() == pytest.approx(0.9) and (df["sector"] == "Unclassified").all()
    with pytest.raises(ValueError):
        ov.parse_holdings_csv(io.StringIO("scheme,weight\nA,1\n"))
    assert len(ov.parse_holdings_csv(io.StringIO(ov.HOLDINGS_TEMPLATE))) == 1


# ---------------------------------------------------------------- scoring + eligibility
def test_models_weights_sum_to_one():
    for g, model in fs.MODELS.items():
        assert sum(w for w, _ in model.values()) == pytest.approx(1.0), g
    assert [w for w, _ in fs.EQUITY.values()] == [0.25, 0.20, 0.20, 0.15, 0.10, 0.10]       # roadmap example
    for model in fs.MODELS.values():
        for _, ms in model.values():
            for m in ms:
                assert fs.direction(m) in (1, -1)


def test_group_of():
    assert fs.group_of("Equity Scheme - Large Cap Fund") == "equity" and fs.group_of("Debt Scheme - Gilt Fund") == "debt"
    assert fs.group_of("Hybrid Scheme - Aggressive Hybrid Fund") == "hybrid" and fs.group_of("Other Scheme - Index Funds") == "passive"
    assert fs.group_of("Commodity: Gold / Silver") == "other" and fs.group_of("") == "equity"


def test_score_group_ranking_and_missing_data():
    t = pd.DataFrame({"median_roll3y": [.15, .10, .05], "pct_3y_below_inflation": [0.0, .2, .5], "sharpe": [1.2, .8, .3], "sortino": [1.5, 1.0, .4],
                      "max_drawdown": [-.2, -.3, -.4], "downside_dev": [.08, .1, .15], "longest_underwater_years": [1, 2, 4],
                      "alpha": [.03, 0, -.03], "pct_1y_lagging": [.2, .5, .8], "expense_ratio": [.007, .01, .015], "top10_concentration": [.4, .5, .6]},
                     index=["good", "mid", "bad"])
    out = fs.score_group(t, "equity")
    assert list(out.index) == ["good", "mid", "bad"] and list(out["Rank"]) == [1, 2, 3]
    assert out.loc["good", "Overall score"] == pytest.approx(100) and out.loc["bad", "Overall score"] == pytest.approx(0)
    assert (out["Data coverage"] == 1).all()
    sparse = t[["median_roll3y", "pct_3y_below_inflation", "expense_ratio"]]                 # rolling 25% + cost 10% = 35% of weight
    o2 = fs.score_group(sparse, "equity")
    assert o2["Data coverage"].iloc[0] == pytest.approx(0.35) and o2["Overall score"].isna().all()
    with pytest.raises(ValueError):
        fs.score_group(t.iloc[:1], "equity")
    # score_all splits peer groups
    groups = pd.Series({"good": "equity", "mid": "equity", "bad": "debt"})
    assert list(fs.score_all(t, groups)) == ["equity"]


def test_extended_table_and_scoring_on_samples():
    navs, bench, meta = dl.sample_universe(end="2025-12-31")
    t = fs.extended_table(navs, dl.sample_factsheet(list(navs)), bench)
    for c in ("sortino", "downside_dev", "alpha", "tracking_diff_abs", "tracking_error", "aum_cr"):
        assert c in t.columns
    groups = pd.Series({n: fs.group_of(m["category"]) for n, m in meta.items()})
    res = fs.score_all(t, groups)
    assert "equity" in res and res["equity"]["Rank"].min() == 1


def test_eligibility_rules():
    t = pd.DataFrame({"history_years": [8.0, 2.0, 8.0, 8.0], "mod_duration": [np.nan, np.nan, 5.0, 1.0], "aaa_share": [np.nan, np.nan, .9, .3]},
                     index=["Large Cap A", "New Fund", "Long Bond", "Credit Fund"])
    groups = pd.Series({"Large Cap A": "equity", "New Fund": "equity", "Long Bond": "debt", "Credit Fund": "debt"})
    issues = [dq.Issue("Large Cap A", "warning", "gap", "x")]
    out = el.evaluate(t, groups, issues, Allocation(0.6, 0.35, 0.05), horizon_years=4.0, profile_index=1)
    assert not out.loc["New Fund", "Research-eligible"] and "years of history" in out.loc["New Fund", "Why"]
    assert out.loc["Large Cap A", "Research-eligible"] and not out.loc["Large Cap A", "Fits investor"]          # 4y < 5y equity minimum
    assert not out.loc["Long Bond", "Fits investor"] and "duration" in out.loc["Long Bond", "Why"]
    assert not out.loc["Credit Fund", "Fits investor"] and "AAA" in out.loc["Credit Fund", "Why"]
    ok = el.evaluate(t.iloc[[0]], groups, [], Allocation(0.6, 0.35, 0.05), horizon_years=10.0, profile_index=3)
    assert ok.loc["Large Cap A", "Fits investor"] and ok.loc["Large Cap A", "Why"].startswith("Eligible")
    none_eq = el.evaluate(t.iloc[[0]], groups, [], Allocation(0.0, 0.9, 0.1), 10.0, 0)
    assert not none_eq.loc["Large Cap A", "Fits investor"]


# ---------------------------------------------------------------- monitoring
def test_drift_and_goal_progress():
    d = mon.allocation_drift({"equity": .6, "debt": .35, "cash": .05}, {"equity": 700, "debt": 250, "cash": 50})
    assert d.set_index("Sleeve").loc["Equity", "Review"] == "Above target: review" and d.set_index("Sleeve").loc["Debt", "Review"] == "Below target: review"
    assert d.set_index("Sleeve").loc["Cash", "Review"] == "Within range" and d["Current"].sum() == pytest.approx(1)
    with pytest.raises(ValueError):
        mon.allocation_drift({"equity": 1}, {"equity": 0})
    g = mon.goal_progress(100_000, 1_000_000, 10, 0, 0.10)
    assert g["on_track_value"] == pytest.approx(1_000_000 / 1.1 ** 10) and g["status"] == "Behind plan"
    assert mon.goal_progress(g["on_track_value"], 1_000_000, 10, 0, 0.10)["status"] == "On track"
    assert mon.goal_progress(2_000_000, 1_000_000, 0, 0, 0.1)["status"] == "Target reached"


def test_portfolio_xirr_and_triggers():
    tx = pd.DataFrame({"date": ["2021-01-01"], "amount": [1000.0]})
    assert mon.portfolio_xirr(tx, 1100.0, date(2022, 1, 1)) == pytest.approx(0.10, abs=1e-6)
    drift = mon.allocation_drift({"equity": .6, "debt": .4}, {"equity": 800, "debt": 200})
    trig = mon.review_triggers({"goal_amount": 1, "income_band": "a"}, {"goal_amount": 2, "income_band": "a"}, drift, date(2024, 1, 1), date(2025, 6, 1))
    assert any("Goal amount" in t for t in trig) and any("drift" in t for t in trig) and any("annual review" in t for t in trig)
    assert not any("Income" in t for t in trig)
    assert mon.review_triggers({}, {}, None, date(2025, 5, 1), date(2025, 6, 1)) == []


def test_material_fund_changes():
    before = {"F": {"mandate": "Large cap", "expense_ratio": 0.0070, "mod_duration": 2.0, "riskometer": "Very High"}}
    after = {"F": {"mandate": "Flexi cap", "expense_ratio": 0.0072, "mod_duration": 3.0, "riskometer": "Very High"}, }
    ch = mon.material_changes(before, after)
    assert any("mandate" in c for c in ch) and any("duration" in c for c in ch) and not any("expense" in c for c in ch)
    assert "no longer" in mon.material_changes(before, {})[0]


def test_xirr_problem_validation():
    import pandas as pd
    from datetime import date, timedelta
    from smart_investor import monitoring as mon
    today = date(2026, 11, 30)
    empty = pd.DataFrame({"date": [], "amount": []})
    assert "no dated" in mon.xirr_problem(empty, 100000.0, today)
    assert "closing" in mon.xirr_problem(empty, 0.0, today)
    recent = pd.DataFrame({"date": [pd.Timestamp(today - timedelta(days=30))], "amount": [1000.0]})
    assert "90 days" in mon.xirr_problem(recent, 1100.0, today)
    ok = pd.DataFrame({"date": [pd.Timestamp(today - timedelta(days=400))], "amount": [1000.0]})
    assert mon.xirr_problem(ok, 1100.0, today) is None
