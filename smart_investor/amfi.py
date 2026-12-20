"""AMFI NAV report ingestion. Never replace a valid snapshot with a failed download."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
import csv
import io
import re
import time

import pandas as pd
import requests

from .data_loader import CACHE_DIR
from .scheme_catalog import parse_sector

URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
REPORT_PAGE = "https://www.amfiindia.com/net-asset-value/nav-download"
CACHE = CACHE_DIR / "NAVAll.txt"


def parse_report(raw: bytes) -> pd.DataFrame:
    rows = []
    category = amc = ""
    fields = {}
    for line in csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";"):
        if not line or not line[0].strip():
            continue
        key = line[0].strip()
        if key.lower() == "scheme code":
            fields = {v.strip().lower(): i for i, v in enumerate(line)}
            if not {"scheme name", "net asset value", "date"} <= fields.keys():
                raise ValueError("Missing AMFI report columns")
        elif len(line) == 1:
            if re.match(r"^(open|close|closed|interval)", key, re.I):
                category, amc = key, ""
            else:
                amc = key
        elif key.isdigit() and fields:
            if len(line) <= max(fields.values()):
                raise ValueError("Incomplete AMFI row")
            def field(name):
                return line[fields[name]].strip() if name in fields else ""
            name = field("scheme name")
            if not name:
                raise ValueError("Missing scheme name")
            plan = field("plan") or ("Direct" if re.search(r"\b(dir|direct)\b", name, re.I) else
                                     "Regular" if re.search(r"\bregular\b", name, re.I) else "Unspecified")
            option = field("option") or ("IDCW / Bonus" if re.search(r"idcw|bonus|payout|reinvest|dividend(?! yield)", name, re.I)
                                         else "Growth" if re.search(r"\bgrowth\b", name, re.I) else "Unspecified")
            rows.append((key, name, amc, category, plan, option, field("net asset value"), field("date"),
                         line[1].strip(), line[2].strip(), parse_sector(name)))
    if not rows:
        raise ValueError("No scheme records in the AMFI report")
    df = pd.DataFrame(rows, columns=["code","name","amc","category","plan","option","nav","date","isin","reinvestment_isin","sector"])
    df["date"] = pd.to_datetime(df.date, format="%d-%b-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df.nav, errors="coerce")
    df.loc[~df.nav.between(0, float("inf"), inclusive="neither"), "nav"] = float("nan")
    if not (df.date.notna() & df.nav.notna()).any():
        raise ValueError("No valid dated NAVs")
    return df.sort_values("date", na_position="first").drop_duplicates("code", keep="last").reset_index(drop=True)


def snapshot(path: Path = CACHE, refresh=False):
    cached = None
    if path.exists():
        try:
            cached = parse_report(path.read_bytes())
        except (OSError, ValueError, csv.Error):
            pass
    if cached is not None and not refresh and time.time() - path.stat().st_mtime < 3600:
        return cached, "AMFI • cached within the last hour"
    try:
        response = requests.get(URL, timeout=(4, 20))
        response.raise_for_status()
        result = parse_report(response.content)
        if len(result) < 1000 or (cached is not None and result.date.max() < cached.date.max()):
            raise ValueError("Incomplete or older report")
    except (requests.RequestException, ValueError, csv.Error) as exc:
        if cached is None:
            raise ValueError("AMFI report unavailable") from exc
        stamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        return cached, f"Offline cache • AMFI downloaded {stamp:%Y-%m-%d %H:%M} UTC"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp.write(response.content)
        Path(tmp.name).replace(path)
    except OSError:
        return result, "AMFI • downloaded, cache unavailable"
    return result, "AMFI • downloaded"


def search(df, text):
    if df.empty:
        return df
    searchable = df[["code","name","amc","category","isin","reinvestment_isin"]].fillna("").agg(" ".join, axis=1).str.lower()
    mask = pd.Series(True, index=df.index)
    for word in text.lower().split():
        mask &= searchable.str.contains(word, regex=False)
    return df[mask].sort_values(["name","code"])
