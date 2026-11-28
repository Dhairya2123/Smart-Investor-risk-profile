"""Visual theme for the Streamlit app: palette, CSS, header, score cards and the default Plotly template.

Presentation only: nothing here touches scoring or analytics.
"""
from __future__ import annotations

import html

import plotly.graph_objects as go
import plotly.io as pio

NAVY, INK, TEAL, TEAL_DARK = "#0B1F3A", "#0F172A", "#0F766E", "#115E59"
TEAL_LIGHT, SKY, AMBER, RED, GREEN, SLATE = "#99D6CF", "#38BDF8", "#D97706", "#B91C1C", "#15803D", "#64748B"
GRID, BORDER, MUTED = "#E2E8F0", "#E2E8F0", "#475569"
COLORWAY = [TEAL, "#1E3A8A", AMBER, "#7C3AED", RED, SLATE]
LEVEL_COLOURS = {"Low": SKY, "Moderate": TEAL, "High": AMBER}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stApp {{ font-family: 'Inter', system-ui, sans-serif; color: {INK}; }}
.block-container {{ max-width: 1280px; padding-top: 1.2rem; padding-bottom: 4rem; }}
#MainMenu, footer {{ visibility: hidden; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* hero */
.si-hero {{ background: linear-gradient(120deg, {NAVY} 0%, #12385F 55%, {TEAL_DARK} 100%); color: #fff; border-radius: 20px;
  padding: 28px 32px; margin: 0 0 14px 0; box-shadow: 0 10px 30px rgba(11,31,58,.18); }}
.si-hero h1 {{ color: #fff; font-size: 2rem; font-weight: 700; margin: 0 0 6px 0; letter-spacing: -.02em; padding: 0; }}
.si-hero p {{ color: #CBD5E1; margin: 0 0 14px 0; font-size: 1rem; }}
.si-badge {{ display: inline-block; background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.22); color: #E2E8F0;
  padding: 4px 12px; border-radius: 999px; font-size: .78rem; margin: 0 8px 6px 0; }}
.si-note {{ background: #FFFBEB; border: 1px solid #FDE68A; color: #78350F; border-radius: 12px; padding: 10px 14px; font-size: .84rem; margin-bottom: 14px; }}

/* tabs: wrap onto several rows instead of hiding the last ones */
[role="tablist"] {{ gap: 4px 20px !important; padding-bottom: 0; flex-wrap: wrap !important; overflow: visible !important; border-bottom: 1px solid {BORDER}; }}
button[role="tab"] {{ border-radius: 10px 10px 0 0; padding: 8px 14px !important; margin: 0 !important; font-weight: 500; color: {MUTED}; border-bottom: 3px solid transparent; }}
button[role="tab"][aria-selected="true"] {{ color: {TEAL}; font-weight: 600; background: #fff; border-bottom: 3px solid {TEAL}; }}
button[role="tab"]:hover {{ color: {TEAL}; background: rgba(15,118,110,.06); }}
[role="tablist"] > div:not([role="tab"]), div[data-baseweb="tab-highlight"], div[data-baseweb="tab-border"] {{ display: none !important; }}

/* headings */
h2, h3 {{ letter-spacing: -.01em; font-weight: 650; }}
h2 {{ margin-top: .4rem; }}

/* cards: metrics, expanders, tables, inputs, alerts */
div[data-testid="stMetric"] {{ background: #fff; border: 1px solid {BORDER}; border-radius: 14px; padding: 14px 16px; box-shadow: 0 1px 2px rgba(15,23,42,.04); }}
details, div[data-testid="stExpander"] {{ border-radius: 14px !important; border: 1px solid {BORDER} !important; background: #fff; }}
div[data-testid="stDataFrame"], div[data-testid="stTable"] {{ border-radius: 12px; overflow: hidden; border: 1px solid {BORDER}; }}
div[data-testid="stAlert"] {{ border-radius: 12px; }}
div[data-baseweb="input"], div[data-baseweb="select"] > div, div[data-baseweb="textarea"] {{ border-radius: 10px !important; }}
.stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] > button {{ border-radius: 10px; font-weight: 600; border: 1px solid {BORDER}; }}
.stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] > button[kind="primary"] {{ background: {TEAL}; border-color: {TEAL}; color: #fff; }}
.stButton > button:hover, .stDownloadButton > button:hover {{ border-color: {TEAL}; color: {TEAL}; }}
div[data-testid="stProgress"] > div > div > div {{ background-color: {TEAL}; }}

/* score cards */
.si-cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin: 6px 0 18px 0; }}
.si-card {{ background: #fff; border: 1px solid {BORDER}; border-radius: 16px; padding: 16px 18px; box-shadow: 0 1px 3px rgba(15,23,42,.05); }}
.si-card.hero {{ background: linear-gradient(135deg, {TEAL} 0%, {TEAL_DARK} 100%); color: #fff; border: none; }}
.si-card .lab {{ font-size: .8rem; color: {MUTED}; font-weight: 500; text-transform: uppercase; letter-spacing: .04em; }}
.si-card.hero .lab, .si-card.hero .sub {{ color: #D1FAE5; }}
.si-card .val {{ font-size: 2.1rem; font-weight: 700; line-height: 1.15; margin: 4px 0 2px 0; }}
.si-card .pill {{ display: inline-block; font-size: .78rem; font-weight: 600; padding: 2px 10px; border-radius: 999px; color: #fff; }}
.si-card .bar {{ height: 6px; background: {GRID}; border-radius: 999px; margin: 10px 0 6px 0; overflow: hidden; }}
.si-card.hero .bar {{ background: rgba(255,255,255,.25); }}
.si-card .bar > span {{ display: block; height: 100%; border-radius: 999px; }}
.si-card .sub {{ font-size: .78rem; color: {MUTED}; }}
@media (max-width: 640px) {{ .si-hero {{ padding: 20px; }} .si-hero h1 {{ font-size: 1.5rem; }} }}
</style>
"""


def register_plotly_template() -> None:
    pio.templates["si"] = go.layout.Template(layout=dict(
        colorway=COLORWAY, font=dict(family="Inter, system-ui, sans-serif", color=INK, size=13),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", title=dict(font=dict(size=16, color=INK), x=0.0),
        xaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID), yaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0), hoverlabel=dict(font=dict(family="Inter")),
        margin=dict(l=40, r=20, t=50, b=40)))
    pio.templates.default = "si"


def apply(st) -> None:
    """Inject the stylesheet and make the Plotly template the default. Call once, right after set_page_config."""
    register_plotly_template()
    st.markdown(CSS, unsafe_allow_html=True)


def hero_html(title: str, subtitle: str, badges: list[str]) -> str:
    chips = "".join(f'<span class="si-badge">{html.escape(b)}</span>' for b in badges)
    return f'<div class="si-hero"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p>{chips}</div>'


def note_html(text: str) -> str:
    return f'<div class="si-note">{html.escape(text)}</div>'


def kpi_cards_html(items: list[dict]) -> str:
    """items: dicts with label, score (0-100), level, sub (optional), hero (bool, optional)."""
    cards = []
    for it in items:
        score = max(0.0, min(100.0, float(it["score"])))
        colour = "#fff" if it.get("hero") else LEVEL_COLOURS.get(it["level"], TEAL)
        pill_bg = "rgba(255,255,255,.22)" if it.get("hero") else LEVEL_COLOURS.get(it["level"], TEAL)
        sub = f'<div class="sub">{html.escape(it["sub"])}</div>' if it.get("sub") else ""
        cards.append(
            f'<div class="si-card{" hero" if it.get("hero") else ""}"><div class="lab">{html.escape(it["label"])}</div>'
            f'<div class="val">{score:.0f}</div><span class="pill" style="background:{pill_bg}">{html.escape(str(it["level"]))}</span>'
            f'<div class="bar"><span style="width:{score:.0f}%;background:{colour}"></span></div>{sub}</div>')
    return f'<div class="si-cards">{"".join(cards)}</div>'
