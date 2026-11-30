import pytest

from smart_investor import focused_portfolio as fp
from smart_investor.funds_catalog import CATEGORIES
from smart_investor import portfolio_builder as pb


def _sum(rows):
    return sum(w for _, w in rows)


def test_long_term_equity_only_when_debt_excluded():
    rows, notes = fp.pick("Moderately Aggressive", 10, exclude_debt=True, include_elss=True, max_funds=6, lump=500_000)
    keys = [k for k, _ in rows]
    assert 5 <= len(keys) <= 6 and abs(_sum(rows) - 1) < 1e-9
    assert "elss" in keys
    assert all(CATEGORIES[k].sleeve == "equity" for k in keys)


def test_max_funds_respected_and_hybrid_when_debt_allowed():
    rows, _ = fp.pick("Aggressive", 8, exclude_debt=False, include_elss=True, max_funds=5, lump=300_000)
    assert len(rows) <= 5 and "balanced_advantage" in [k for k, _ in rows] and abs(_sum(rows) - 1) < 1e-9


def test_short_horizon_is_debt_only_and_skips_elss():
    rows, notes = fp.pick("Aggressive", 2, include_elss=True)
    assert all(CATEGORIES[k].sleeve in ("debt", "cash") for k, _ in rows)
    assert any("ELSS" in n for n in notes)
    assert "liquid" in [k for k, _ in fp.pick("Moderate", 0.5)[0]]


def test_elss_weight_fills_80c_and_is_clipped():
    assert fp.elss_weight(0, 12_500) == pytest.approx(1.0 * 0.30)   # 1.5L a year is 100% -> clipped to 30%
    assert fp.elss_weight(1_500_000, 0) == pytest.approx(0.10)
    assert fp.elss_weight(100_000_000, 0) == fp.MIN_ELSS_WEIGHT


def test_holdings_project():
    rows, _ = fp.pick("Moderate", 10, include_elss=True, lump=500_000)
    h = fp.to_holdings(rows, 500_000, 0)
    assert h["Lump sum (₹)"].sum() == 500_000
    assert pb.project(h, 10)["base"] > 500_000


@pytest.mark.parametrize("prof", ["Conservative", "Moderately Conservative", "Moderate", "Moderately Aggressive", "Aggressive"])
def test_long_term_list_has_five_or_six_funds_with_elss(prof):
    rows, _ = fp.pick(prof, 12, True, True, 6, 500_000)
    assert 5 <= len(rows) <= 6
