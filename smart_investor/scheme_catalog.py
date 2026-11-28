"""Scheme catalogue for the fund pickers: list every mutual-fund scheme on mfapi.in and filter by AMC, category, sector/theme and plan.

mfapi.in's list endpoint returns only a scheme code and name, so AMC, category, sector, plan and option are INFERRED FROM THE NAME.
That is a convenience filter, not an authoritative classification: after a scheme is loaded the app shows the AMFI category and fund
house returned by the API, and the factsheet is the final word.
"""
from __future__ import annotations

import re

import pandas as pd

MFAPI_LIST = "https://api.mfapi.in/mf"
ALL = "All"

# (display name, lower-case name prefixes). The longest matching prefix wins.
AMCS: list[tuple[str, tuple[str, ...]]] = [
    ("Aditya Birla Sun Life", ("aditya birla sun life", "birla sun life", "absl")), ("Axis", ("axis",)),
    ("Bajaj Finserv", ("bajaj finserv",)), ("Bandhan", ("bandhan", "idfc")), ("Bank of India", ("bank of india", "boi axa")),
    ("Baroda BNP Paribas", ("baroda bnp paribas", "baroda pioneer", "bnp paribas")), ("Canara Robeco", ("canara robeco",)),
    ("DSP", ("dsp",)), ("Edelweiss", ("edelweiss",)), ("Franklin Templeton", ("franklin", "templeton")),
    ("Groww", ("groww", "indiabulls")), ("HDFC", ("hdfc",)), ("Helios", ("helios",)), ("HSBC", ("hsbc", "l&t", "l & t")),
    ("ICICI Prudential", ("icici prudential", "icici pru")), ("Invesco", ("invesco",)), ("ITI", ("iti ",)),
    ("JM Financial", ("jm financial", "jm ")), ("Kotak", ("kotak",)), ("LIC", ("lic mf", "lic ")),
    ("Mahindra Manulife", ("mahindra manulife",)), ("Mirae Asset", ("mirae asset",)), ("Motilal Oswal", ("motilal oswal",)),
    ("Navi", ("navi",)), ("Nippon India", ("nippon india", "reliance")), ("NJ", ("nj ",)), ("Old Bridge", ("old bridge",)),
    ("Parag Parikh (PPFAS)", ("parag parikh", "ppfas")), ("PGIM India", ("pgim india", "dhfl pramerica")),
    ("Quant", ("quant ",)), ("Quantum", ("quantum",)), ("Samco", ("samco",)), ("SBI", ("sbi",)), ("Shriram", ("shriram",)),
    ("Sundaram", ("sundaram",)), ("Tata", ("tata",)), ("Taurus", ("taurus",)), ("Trust", ("trust mf", "trustmf")),
    ("UTI", ("uti",)), ("Union", ("union",)), ("WhiteOak Capital", ("whiteoak",)), ("Zerodha", ("zerodha",)),
    ("360 ONE", ("360 one", "iifl")), ("Angel One", ("angel one",)), ("Unifi", ("unifi",)),
]
_PREFIXES = sorted(((p, n) for n, ps in AMCS for p in ps), key=lambda x: -len(x[0]))

# Ordered rules: first match wins. Debt and hybrid first so that e.g. "Banking & PSU Debt" is not read as a banking sector fund.
CATEGORY_RULES: list[tuple[str, str]] = [
    ("overnight", "Debt: Overnight / Liquid"), ("liquid", "Debt: Overnight / Liquid"), ("money market", "Debt: Money Market"),
    ("ultra short", "Debt: Ultra / Low Duration"), ("low duration", "Debt: Ultra / Low Duration"),
    ("short duration", "Debt: Short Duration"), ("short term", "Debt: Short Duration"), ("banking & psu", "Debt: Banking & PSU"),
    ("banking and psu", "Debt: Banking & PSU"), ("corporate bond", "Debt: Corporate Bond"), ("credit risk", "Debt: Credit Risk"),
    ("gilt", "Debt: Gilt"), ("dynamic bond", "Debt: Dynamic Bond"), ("floater", "Debt: Floater"), ("bond", "Debt: Other"),
    ("balanced advantage", "Hybrid: Balanced Advantage"), ("dynamic asset", "Hybrid: Balanced Advantage"),
    ("aggressive hybrid", "Hybrid: Aggressive"), ("equity & debt", "Hybrid: Aggressive"), ("conservative hybrid", "Hybrid: Conservative"),
    ("equity savings", "Hybrid: Equity Savings"), ("arbitrage", "Hybrid: Arbitrage"), ("multi asset", "Hybrid: Multi Asset"),
    ("hybrid", "Hybrid: Other"), ("gold", "Commodity: Gold / Silver"), ("silver", "Commodity: Gold / Silver"),
    ("fund of fund", "Fund of funds"), ("fof", "Fund of funds"), ("elss", "Equity: ELSS / Tax saver"), ("tax saver", "Equity: ELSS / Tax saver"),
    ("large & mid", "Equity: Large & Mid Cap"), ("large and mid", "Equity: Large & Mid Cap"), ("large cap", "Equity: Large Cap"),
    ("largecap", "Equity: Large Cap"), ("bluechip", "Equity: Large Cap"), ("blue chip", "Equity: Large Cap"), ("nifty 50", "Equity: Large Cap"),
    ("sensex", "Equity: Large Cap"), ("mid cap", "Equity: Mid Cap"), ("midcap", "Equity: Mid Cap"), ("small cap", "Equity: Small Cap"),
    ("smallcap", "Equity: Small Cap"), ("flexi cap", "Equity: Flexi Cap"), ("flexicap", "Equity: Flexi Cap"), ("multi cap", "Equity: Multi Cap"),
    ("multicap", "Equity: Multi Cap"), ("focused", "Equity: Focused"), ("value", "Equity: Value / Contra"), ("contra", "Equity: Value / Contra"),
    ("dividend yield", "Equity: Dividend Yield"), ("international", "International"), ("global", "International"), ("us equity", "International"),
    ("nasdaq", "International"), ("overseas", "International"),
]
SECTOR_RULES: list[tuple[str, str]] = [
    ("banking and financial", "Banking & Financial"), ("banking & financial", "Banking & Financial"), ("bank", "Banking & Financial"),
    ("financial services", "Banking & Financial"), ("finance", "Banking & Financial"), ("technology", "IT / Technology"),
    ("digital", "IT / Technology"), ("nifty it", "IT / Technology"), (" it fund", "IT / Technology"), ("pharma", "Pharma / Healthcare"),
    ("healthcare", "Pharma / Healthcare"), ("health care", "Pharma / Healthcare"), ("fmcg", "FMCG / Consumption"),
    ("consumption", "FMCG / Consumption"), ("consumer", "FMCG / Consumption"), ("auto", "Automobile"), ("mobility", "Automobile"),
    ("infrastructure", "Infrastructure"), ("infra", "Infrastructure"), ("manufacturing", "Manufacturing"), ("metal", "Metals / Commodities"),
    ("commodit", "Metals / Commodities"), ("energy", "Energy / Power"), ("power", "Energy / Power"), ("oil", "Energy / Power"),
    ("psu", "PSU"), ("realty", "Realty"), ("real estate", "Realty"), ("esg", "ESG"), ("defence", "Defence"), ("transport", "Transportation"),
    ("media", "Media / Entertainment"), ("innovation", "Innovation / Thematic"), ("opportunit", "Innovation / Thematic"),
]


def parse_amc(name: str) -> str:
    n = name.lower().strip()
    for prefix, amc in _PREFIXES:
        if n.startswith(prefix):
            return amc
    first = re.split(r"[\s\-]+", name.strip())[0]
    return first.title() if first else "Other"


def parse_category(name: str) -> str:
    n = " " + name.lower().replace("-", " ") + " "
    for kw, label in CATEGORY_RULES:
        if kw in n:
            return label
    if "index" in n or " etf" in n:
        return "Index fund / ETF"
    return "Sectoral / Thematic" if parse_sector(name) != "General" else "Other"


def parse_sector(name: str) -> str:
    n = " " + name.lower().replace("-", " ") + " "
    n_clean = n.replace("banking & psu", " ").replace("banking and psu", " ")        # a debt category, not the banking sector
    for kw, label in SECTOR_RULES:
        if kw in n_clean:
            return label
    return "General"


def parse_plan(name: str) -> str:
    if re.search(r"\betf\b", name, re.I):          # exchange-traded funds have no Direct/Regular split
        return "Direct"
    return "Direct" if re.search(r"\bdirect\b|\bdir\b", name, re.I) else "Regular"


def parse_option(name: str) -> str:
    if re.search(r"idcw|dividend|bonus|payout|reinvest", name, re.I):
        return "IDCW / Bonus"
    return "Growth"


def build_catalog(raw: list[dict]) -> pd.DataFrame:
    """raw = [{'schemeCode':..., 'schemeName':...}, ...] -> one row per scheme with inferred AMC, category, sector, plan, option."""
    df = pd.DataFrame(raw)
    if df.empty or not {"schemeCode", "schemeName"} <= set(df.columns):
        return pd.DataFrame(columns=["code", "name", "amc", "category", "sector", "plan", "option"])
    df = df.dropna(subset=["schemeCode", "schemeName"]).drop_duplicates("schemeCode")
    out = pd.DataFrame({"code": df["schemeCode"].astype(str), "name": df["schemeName"].astype(str).str.strip()})
    out["amc"] = out["name"].map(parse_amc)
    out["category"] = out["name"].map(parse_category)
    out["sector"] = out["name"].map(parse_sector)
    out["plan"] = out["name"].map(parse_plan)
    out["option"] = out["name"].map(parse_option)
    return out.reset_index(drop=True)


def fetch_all_schemes(timeout: int = 30, page_size: int = 10000, max_pages: int = 100) -> list[dict]:
    """Download the full scheme list from mfapi.in (paginated with limit/offset). Raises on network errors."""
    import requests
    seen: dict[str, dict] = {}
    offset = 0
    for _ in range(max_pages):
        r = requests.get(MFAPI_LIST, params={"limit": page_size, "offset": offset}, timeout=timeout)
        r.raise_for_status()
        batch = r.json()
        if not isinstance(batch, list) or not batch:
            break
        before = len(seen)
        for item in batch:
            seen[str(item.get("schemeCode"))] = item
        if len(seen) == before:          # server ignored paging and repeated itself
            break
        offset += len(batch)
    return list(seen.values())


def filter_catalog(cat: pd.DataFrame, amc: str = ALL, category: str = ALL, sector: str = ALL, plan: str = "Direct",
                   growth_only: bool = True, text: str = "") -> pd.DataFrame:
    m = pd.Series(True, index=cat.index)
    if amc != ALL:
        m &= cat["amc"] == amc
    if category != ALL:
        m &= cat["category"] == category
    if sector != ALL:
        m &= cat["sector"] == sector
    if plan in ("Direct", "Regular"):
        m &= cat["plan"] == plan
    if growth_only:
        m &= cat["option"] == "Growth"
    for tok in text.lower().split():
        m &= cat["name"].str.lower().str.contains(re.escape(tok))
    return cat[m].sort_values("name")


def load_catalog(cache_file, max_age_days: float = 7.0, fetcher=None) -> pd.DataFrame:
    """Catalogue from a local cache if fresh, otherwise downloaded (and cached). Raises if neither works."""
    import json
    import time
    from pathlib import Path
    cache = Path(cache_file)
    if cache.exists() and (time.time() - cache.stat().st_mtime) < max_age_days * 86400:
        try:
            return build_catalog(json.loads(cache.read_text()))
        except ValueError:
            pass
    raw = (fetcher or fetch_all_schemes)()
    if not raw:
        raise RuntimeError("mfapi.in returned an empty scheme list")
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps(raw))
    return build_catalog(raw)
