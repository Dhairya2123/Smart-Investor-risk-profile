import numpy as np
import pandas as pd
import pytest

from smart_investor import strategy, allocation, category_metrics, data_loader, fund_scoring
from smart_investor.data_quality import Issue
from smart_investor.risk_engine import PROFILES


def test_profiles():
    for group in ("equity", "hybrid", "debt", "passive"):
        for profile in PROFILES:
            weights = strategy.profile_weights(group, profile)
            assert sum(weights.values()) == pytest.approx(1)
            assert min(weights.values()) >= 0
    assert strategy.profile_weights("equity", "Conservative")["Downside protection"] > .2


def test_peer_checks():
    assert strategy.peer_problem(["a", "b"], {"a": "Large Cap", "b": "Small Cap"})
    assert strategy.peer_problem(["Direct", "Regular"], {"Direct": "Debt", "Regular": "Debt"})
    assert strategy.peer_problem(["a", "b"], {"a": "Large Cap", "b": "large cap"}) is None


def test_screen_before_rank():
    navs, bench, _ = data_loader.sample_universe()
    a, b = list(navs)[:2]
    table = fund_scoring.extended_table({a: navs[a], b: navs[b]}, benchmark=bench)
    table.loc["stale"] = table.loc[a]
    issues = [Issue("stale", "error", "stale", "Old prices")]
    alloc = allocation.allocation_for("Moderate", 10)
    checks, scores, _ = strategy.screen(table, "Large Cap", "equity", issues, alloc, 10, "Moderate")
    assert set(scores.index) == {a, b}
    assert not checks.at["stale", "Research-eligible"]
    assert strategy.screen(table, "Large Cap", "equity", issues, alloc, 2, "Moderate")[1].empty
    assert strategy.screen(table, "Small-Cap", "equity", issues, alloc, 10, "Conservative")[1].empty
    assert strategy.screen(table, "Debt", "debt", issues, alloc, 10, "Moderate")[1].empty
    assert np.isnan(category_metrics.information_ratio(bench, bench))
    assert np.isfinite(table.at[a, "information_ratio"])
