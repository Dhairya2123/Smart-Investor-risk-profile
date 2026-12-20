import pandas as pd
import pytest
import requests

from smart_investor import amfi
from smart_investor.brief import QUESTIONS
from smart_investor.questionnaire import InvestorInputs, missing_questions
from smart_investor.risk_engine import assess, CAPACITY_CAPS
from smart_investor.samples import PERSONAS_FULL

REPORT = b"""Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date
Open Ended Schemes (Equity Scheme - Flexi Cap Fund)
Test Mutual Fund
100001;ISIN1;-;Test Direct Growth;22.0001;11-Dec-2026
100002;ISIN2;-;Test Regular IDCW;N.A.;10-Dec-2026
"""


def test_report():
    df = amfi.parse_report(REPORT)
    assert list(amfi.search(df, "isin1 direct").code) == ["100001"]
    assert df.iloc[0].amc == "Test Mutual Fund"
    assert pd.isna(df.iloc[0].nav)
    assert df.iloc[1].nav == 22.0001
    assert len(amfi.search(df, "100002")) == 1
    with pytest.raises(ValueError):
        amfi.parse_report(b"<html>Error</html>")


def test_refresh_failure(tmp_path, monkeypatch):
    path = tmp_path / "NAVAll.txt"
    path.write_bytes(REPORT)
    def fail(*args, **kwargs):
        raise requests.ConnectionError()
    monkeypatch.setattr(requests, "get", fail)
    df, note = amfi.snapshot(path, refresh=True)
    assert len(df) == 2 and note.startswith("Offline") and path.read_bytes() == REPORT


def test_short_form():
    keys = {q.key for q in QUESTIONS if q.required}
    assert len(keys) == 25 and all(k in keys for k, _ in CAPACITY_CAPS)
    for answers in PERSONAS_FULL.values():
        a = {k: answers.get(k) for k in keys}
        a["goal_years"] = 8.0
        inputs = InvestorInputs(a, brief=True)
        assert not missing_questions(inputs)
        result = assess(inputs)
        assert result.confidence != "High"
        assert set(result.breakdown) <= keys | {"horizon"}
        assert result.overall == min(result.tolerance, result.capacity)
        for (key, value), cap in CAPACITY_CAPS.items():
            assert assess(InvestorInputs(dict(a, **{key:value}), brief=True)).capacity <= cap


def test_directory_to_comparison(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from smart_investor import directory, data_loader, scheme_catalog
    from pathlib import Path
    df = amfi.parse_report(REPORT)
    monkeypatch.setattr(directory, "current", lambda: (df, "AMFI test"))
    monkeypatch.setattr(scheme_catalog, "load_catalog", lambda *args, **kwargs: df)
    def history(code):
        series = pd.Series(range(10, 1010), index=pd.bdate_range("2022-01-01", periods=1000))
        return series, dict(name="Test Direct Growth", category="Equity", fund_house="Test", source="test")
    monkeypatch.setattr(data_loader, "fetch_nav", history)
    at = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=100).run()
    at.button(key="cta_group_Fund Directory").click().run()
    assert not at.exception
    at.multiselect(key="directory_selection").select("Test Direct Growth (100001)").run()
    next(b for b in at.button if "Compare selected" in b.label).click().run()
    assert not at.exception and "Test Direct Growth (100001)" in at.session_state["export_navs"]

