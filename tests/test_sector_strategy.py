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
