from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from smart_investor import sector_strategy as sector


def test_sector_eligibility():
    r = SimpleNamespace(tolerance_level="High", profile="Moderately Aggressive", liquidity_horizon=7)
    assert sector.eligible(r)
    for field, value in (("tolerance_level", "Moderate"), ("profile", "Moderate"), ("liquidity_horizon", 6)):
        assert not sector.eligible(SimpleNamespace(**{**vars(r), field: value}))
    assert not sector.eligible(None)
    assert sum(sector.WEIGHTS.values()) == pytest.approx(1)


def test_returns_and_ongoing_dry_period():
    dates = pd.bdate_range("2019-01-01", "2025-12-31")
    growth = pd.Series(100 * 1.10 ** ((dates - dates[0]).days / 365.25), index=dates)
    loss = pd.Series(100., index=dates)
    loss.loc["2024-01-01":] = 80.
    result, skipped = sector.compare({"A": growth, "B": loss, "recent": growth.tail(500),
                                      "stale": growth.iloc[:-50]}, dates[-1])
    assert set(skipped) == {"recent", "stale"}
    assert result.at["A", "Rank"] == 1
    for col in ["1Y return", "3Y CAGR", "5Y CAGR"]:
        assert result.at["A", col] == pytest.approx(.10, abs=.001)
    assert result.at["B", "Worst drawdown"] == pytest.approx(-.2)
    assert result.at["B", "Current below peak (days)"] == (dates[-1] - pd.Timestamp("2023-12-29")).days
    assert result.at["B", "Longest negative 1Y spell (days)"] > 350
    assert result.at["B", "Negative 1Y windows"] > 0


def test_recovered_and_single_peer():
    dates = pd.bdate_range("2019-01-01", "2025-12-31")
    nav = pd.Series(100., index=dates)
    nav.iloc[-20:-5] = 90.
    result, _ = sector.compare({"fund": nav}, dates[-1])
    assert "Rank" not in result
    assert result.at["fund", "Current below peak (days)"] == 0
    assert result.at["fund", "Longest below peak (days)"] == (dates[-5] - dates[-21]).days


def test_switch_direction_and_dry_period_veto():
    dates = pd.bdate_range("2019-01-01", "2025-12-31")
    growth = pd.Series(100 * 1.10 ** ((dates - dates[0]).days / 365.25), index=dates)
    laggard = pd.Series(np.linspace(100, 80, len(dates)), index=dates)
    navs = {"Old": laggard, "Peer": growth}
    table, _ = sector.compare(navs, dates[-1])
    row = sector.switch_review(navs, table, "Old").iloc[0]
    assert row["Review now"] and row["Alternative"] == "Peer"
    assert row["3Y leads out of 4"] == 4
    assert not sector.switch_review(navs, table, "Peer").iloc[0]["Review now"]
    table.at["Old", "Longest below peak (days)"] = 0
    assert not sector.switch_review(navs, table, "Old").iloc[0]["Review now"]
    with pytest.raises(ValueError):
        sector.switch_review(navs, table, "Unknown")


def test_recent_jump_alone_cannot_trigger_review():
    dates = pd.bdate_range("2019-01-01", "2025-12-31")
    held = pd.Series(np.linspace(100, 110, len(dates)), index=dates)
    peer = pd.Series(100., index=dates)
    peer.iloc[-1] = 120.
    navs = {"Old": held, "Peer": peer}
    table, _ = sector.compare(navs, dates[-1])
    table.at["Old", "Longest below peak (days)"] = 20
    table.at["Peer", "Score"] = 100
    row = sector.switch_review(navs, table, "Old").iloc[0]
    assert row["3Y leads out of 4"] == 1 and not row["Review now"]
