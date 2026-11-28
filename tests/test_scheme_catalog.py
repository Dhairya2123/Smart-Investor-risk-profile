import json

import pandas as pd
import pytest

from smart_investor import scheme_catalog as sc

RAW = [{"schemeCode": i, "schemeName": n} for i, n in enumerate([
    "HDFC Flexi Cap Fund - Direct Plan - Growth Option", "HDFC Flexi Cap Fund - Regular Plan - Growth",
    "HDFC Flexi Cap Fund - Direct Plan - IDCW", "HDFC Small Cap Fund - Direct Plan - Growth",
    "Nippon India Small Cap Fund - Direct Plan Growth Plan - Growth Option", "SBI Banking & PSU Fund - Direct Plan - Growth",
    "Nippon India Banking & Financial Services Fund - Direct - Growth", "Kotak Nifty Bank ETF", "SBI Pharma Fund - Direct - Growth",
    "ICICI Prudential Bluechip Fund - Direct Plan - Growth", "UTI Nifty 50 Index Fund - Direct Plan - Growth"], start=100)]


def test_parsing():
    assert sc.parse_amc("ICICI Prudential Bluechip Fund") == "ICICI Prudential"
    assert sc.parse_amc("Parag Parikh Flexi Cap Fund") == "Parag Parikh (PPFAS)"
    assert sc.parse_amc("Unknownco Equity Fund") == "Unknownco"
    assert sc.parse_category("SBI Banking & PSU Fund") == "Debt: Banking & PSU"
    assert sc.parse_sector("SBI Banking & PSU Fund") == "General"            # debt category, not the banking sector
    assert sc.parse_category("X Banking & Financial Services Fund") == "Sectoral / Thematic"
    assert sc.parse_sector("X Banking & Financial Services Fund") == "Banking & Financial"
    assert sc.parse_category("HDFC Small Cap Fund") == "Equity: Small Cap"
    assert sc.parse_option("A Fund - IDCW") == "IDCW / Bonus" and sc.parse_option("A Fund - Growth") == "Growth"
    assert sc.parse_plan("A - Direct Plan") == "Direct" and sc.parse_plan("A - Regular Plan") == "Regular"
    assert sc.parse_plan("Kotak Nifty Bank ETF") == "Direct"


def test_filters():
    cat = sc.build_catalog(RAW)
    assert len(cat) == len(RAW)
    r = sc.filter_catalog(cat, amc="HDFC")                                   # default: Direct + Growth only
    assert set(r["name"]) == {"HDFC Flexi Cap Fund - Direct Plan - Growth Option", "HDFC Small Cap Fund - Direct Plan - Growth"}
    assert len(sc.filter_catalog(cat, amc="HDFC", plan="Both", growth_only=False)) == 4
    assert len(sc.filter_catalog(cat, category="Equity: Small Cap")) == 2
    assert len(sc.filter_catalog(cat, amc="Nippon India", category="Equity: Small Cap")) == 1
    assert len(sc.filter_catalog(cat, sector="Banking & Financial")) == 2   # bank fund + bank ETF
    assert len(sc.filter_catalog(cat, text="small cap")) == 2
    assert sc.filter_catalog(cat, text="zzz").empty


def test_build_catalog_handles_bad_input():
    assert sc.build_catalog([]).empty
    assert len(sc.build_catalog(RAW + RAW)) == len(RAW)                    # duplicates removed


def test_load_catalog_cache(tmp_path):
    f = tmp_path / "schemes.json"
    calls = []
    def fetcher():
        calls.append(1)
        return RAW
    assert len(sc.load_catalog(f, fetcher=fetcher)) == len(RAW) and f.exists()
    assert len(sc.load_catalog(f, fetcher=fetcher)) == len(RAW) and len(calls) == 1   # second call served from cache
    with pytest.raises(RuntimeError):
        sc.load_catalog(tmp_path / "x.json", fetcher=lambda: [])


def test_fetch_all_schemes_paginates(monkeypatch):
    import requests
    pages = {0: RAW[:6], 6: RAW[6:], 11: []}
    class R:
        def __init__(s, d): s.d = d
        def raise_for_status(s): pass
        def json(s): return s.d
    monkeypatch.setattr(requests, "get", lambda url, params=None, timeout=0: R(pages.get(params["offset"], [])))
    assert len(sc.fetch_all_schemes()) == len(RAW)
    monkeypatch.setattr(requests, "get", lambda url, params=None, timeout=0: R(RAW))   # server ignores paging
    assert len(sc.fetch_all_schemes()) == len(RAW)


def test_meta_cache_roundtrip(tmp_path):
    from smart_investor import data_loader as dl
    p = tmp_path / "m.txt"
    p.write_text("Old Style Name")
    assert dl._read_meta(p, 1)["name"] == "Old Style Name"
    p.write_text(json.dumps({"name": "N", "category": "C", "fund_house": "F"}))
    assert dl._read_meta(p, 1) == {"name": "N", "category": "C", "fund_house": "F"}
