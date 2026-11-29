"""Holdings overlap and concentration for a set of schemes.

Holdings come from AMC monthly factsheets and are entered or uploaded by the user (CSV columns: scheme, holding, weight, sector optional,
as_of optional). Weights may be fractions (0.052) or percents (5.2); a column summing above 1.5 is treated as percent.
Thresholds are illustrative and meant to be validated.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

ISSUER_LIMIT = 0.10        # one issuer above 10% of the portfolio
TOP5_LIMIT = 0.40          # top five issuers above 40%
SECTOR_LIMIT = 0.35        # one sector above 35%
OVERLAP_HIGH = 0.40        # two schemes sharing more than 40% of their weight

HOLDINGS_TEMPLATE = ("scheme,holding,weight,sector,as_of\n"
                     "Fund name exactly as loaded,Example Bank Ltd,7.5,Financial Services,2026-10-31\n"
                     "# weights in % or as fractions; one row per holding; delete this comment row.,,,,\n")


def parse_holdings_csv(buffer) -> pd.DataFrame:
    text = buffer.read() if hasattr(buffer, "read") else open(buffer).read()
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    df = pd.read_csv(io.StringIO("\n".join(lines)))
    df.columns = [c.strip().lower() for c in df.columns]
    missing = {"scheme", "holding", "weight"} - set(df.columns)
    if missing:
        raise ValueError(f"Holdings CSV is missing column(s): {', '.join(sorted(missing))}.")
    df["weight"] = pd.to_numeric(df["weight"], errors="coerce").astype(float)
    df = df.dropna(subset=["weight"])
    for sch, g in df.groupby("scheme"):
        if g["weight"].sum() > 1.5:
            df.loc[g.index, "weight"] = g["weight"] / 100.0
    if "sector" not in df.columns:
        df["sector"] = "Unclassified"
    df["sector"] = df["sector"].fillna("Unclassified")
    df["holding"] = df["holding"].astype(str).str.strip()
    return df.reset_index(drop=True)


def pairwise_overlap(holdings: pd.DataFrame) -> pd.DataFrame:
    """Overlap of A and B = sum over common holdings of min(weight in A, weight in B). Diagonal is 1."""
    schemes = list(dict.fromkeys(holdings["scheme"]))
    w = {s: holdings[holdings["scheme"] == s].groupby("holding")["weight"].sum() for s in schemes}
    m = pd.DataFrame(np.eye(len(schemes)), index=schemes, columns=schemes)
    for i, a in enumerate(schemes):
        for b in schemes[i + 1:]:
            common = w[a].index.intersection(w[b].index)
            m.loc[a, b] = m.loc[b, a] = float(np.minimum(w[a][common], w[b][common]).sum())
    return m


def portfolio_exposure(holdings: pd.DataFrame, weights: dict[str, float]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Look-through exposure by issuer and by sector: each scheme's holding weights x that scheme's portfolio weight."""
    h = holdings[holdings["scheme"].isin(weights)].copy()
    h["exposure"] = h["weight"] * h["scheme"].map(weights)
    issuer = h.groupby("holding")["exposure"].sum().sort_values(ascending=False).rename("Portfolio exposure").to_frame()
    sector = h.groupby("sector")["exposure"].sum().sort_values(ascending=False).rename("Portfolio exposure").to_frame()
    return issuer, sector


def concentration_flags(issuer: pd.DataFrame, sector: pd.DataFrame, overlap: pd.DataFrame | None = None) -> list[str]:
    out = []
    for name, v in issuer["Portfolio exposure"].items():
        if v > ISSUER_LIMIT:
            out.append(f"Issuer concentration: {name} is {v:.1%} of the portfolio (limit {ISSUER_LIMIT:.0%}).")
    top5 = issuer["Portfolio exposure"].head(5).sum() if len(issuer) else 0.0
    if top5 > TOP5_LIMIT:
        out.append(f"Top five issuers make up {top5:.1%} of the portfolio (limit {TOP5_LIMIT:.0%}).")
    for name, v in sector["Portfolio exposure"].items():
        if v > SECTOR_LIMIT and name != "Unclassified":
            out.append(f"Sector concentration: {name} is {v:.1%} of the portfolio (limit {SECTOR_LIMIT:.0%}).")
    if overlap is not None:
        s = list(overlap.index)
        for i, a in enumerate(s):
            for b in s[i + 1:]:
                if overlap.loc[a, b] > OVERLAP_HIGH:
                    out.append(f"High overlap: {a} and {b} share {overlap.loc[a, b]:.0%} of their holdings.")
    return out


def sample_holdings(schemes: list[str]) -> pd.DataFrame:
    """SYNTHETIC holdings for demonstration (made-up issuers and weights)."""
    issuers = [("Alpha Bank", "Financial Services"), ("Beta Infotech", "IT"), ("Gamma Motors", "Automobile"), ("Delta Pharma", "Healthcare"),
               ("Epsilon Energy", "Energy"), ("Zeta Foods", "FMCG"), ("Eta Finance", "Financial Services"), ("Theta Metals", "Metals"),
               ("Iota Telecom", "Telecom"), ("Kappa Cement", "Materials")]
    rng = np.random.default_rng(5)
    rows = []
    for k, s in enumerate(schemes):
        picks = rng.choice(len(issuers), size=7, replace=False)
        w = np.sort(rng.dirichlet(np.ones(7)) * 0.62)[::-1]
        rows += [{"scheme": s, "holding": issuers[i][0], "weight": float(x), "sector": issuers[i][1], "as_of": "SYNTHETIC"} for i, x in zip(picks, w)]
    return pd.DataFrame(rows)
