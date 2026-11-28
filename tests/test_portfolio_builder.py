import math

import pandas as pd
import pytest

from smart_investor import portfolio_builder as pb
from smart_investor.allocation import allocation_for
from smart_investor.funds_catalog import PROFILE_MIX
from smart_investor.risk_engine import PROFILES, future_value
from smart_investor.report import portfolio_section


@pytest.mark.parametrize("profile", PROFILES)
def test_amounts_sum_exactly(profile):
    df = pb.holdings(profile, allocation_for(profile, 10), 1_234_567, 7_777)
    assert df["Lump sum (₹)"].sum() == 1_234_567
    assert df["Monthly SIP (₹)"].sum() == 7_777
    assert df["Weight"].sum() == pytest.approx(1.0, abs=1e-3)
    assert (df["Lump sum (₹)"] >= 0).all()


def test_holdings_validation():
    al = allocation_for("Moderate", 10)
    with pytest.raises(ValueError):
        pb.holdings("Moderate", al, 0, 0)
    with pytest.raises(ValueError):
        pb.holdings("Moderate", al, -5, 100)


def test_every_category_has_assumptions():
    keys = {k for p in PROFILE_MIX.values() for s in p.values() for k, _ in s}
    assert keys <= set(pb.CATEGORY_ASSUMPTIONS)


def test_base_case_hand_check_single_category():
    df = pd.DataFrame([{"key": "liquid", "Category": "x", "Sleeve": "Cash", "Weight": 1.0, "Lump sum (₹)": 100000, "Monthly SIP (₹)": 0}])
    a = {"liquid": (0.06, 0.0)}
    p = pb.project(df, 5, 0.06, a)
    assert p["base"] == pytest.approx(future_value(100000, 0, 0.06, 5))
    assert p["low"] == pytest.approx(p["base"]) == pytest.approx(p["high"])      # zero volatility -> no range
    assert p["annual_return_base"] == pytest.approx(0.06, abs=1e-6)
    assert p["base_real"] == pytest.approx(p["base"] / 1.06 ** 5)
    assert p["invested"] == 100000


def test_ordering_range_and_sip_invested():
    df = pb.holdings("Moderate", allocation_for("Moderate", 10), 500_000, 10_000)
    for y in pb.HORIZONS:
        p = pb.project(df, y)
        assert p["low"] < p["base"] < p["high"]
        assert p["invested"] == 500_000 + 10_000 * 12 * y
    t = pb.projection_table(df)
    assert list(t["Horizon (years)"]) == [1, 3, 5, 10]
    assert t["Base case (₹)"].is_monotonic_increasing
    # annual-return spread narrows with the holding period
    spread = t["Annual return - high"] - t["Annual return - low"]
    assert spread.is_monotonic_decreasing


def test_more_equity_more_volatility():
    vols = [pb.portfolio_volatility(pb.holdings(p, allocation_for(p, 20), 100000, 0)) for p in PROFILES]
    assert vols == sorted(vols) and vols[0] < vols[-1]


def test_category_values_sum_to_portfolio_base():
    df = pb.holdings("Aggressive", allocation_for("Aggressive", 15), 800_000, 5_000)
    cp = pb.category_projection(df)
    for h in pb.HORIZONS:
        assert cp[f"Base value after {h}y (₹)"].sum() == pytest.approx(pb.project(df, h)["base"])


def test_edited_assumptions_flow_through():
    df = pb.holdings("Moderate", allocation_for("Moderate", 10), 100000, 0)
    hi = {k: (v[0] + 0.02, v[1]) for k, v in pb.CATEGORY_ASSUMPTIONS.items()}
    assert pb.project(df, 5, 0.06, hi)["base"] > pb.project(df, 5)["base"]


def test_fan_and_report_section():
    df = pb.holdings("Moderate", allocation_for("Moderate", 10), 500_000, 0)
    f = pb.fan(df, 10)
    assert len(f) == 11 and f.loc[0, "Base"] == 500_000 and f["Base"].is_monotonic_increasing
    md = portfolio_section("Moderate", df, pb.projection_table(df), 500_000, 0)
    assert "not forecasts" in md and "₹500,000" in md and "Illustrative portfolio" in md
