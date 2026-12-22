"""Visual theme for the Streamlit app: palette, CSS, header, score cards and the default Plotly template.

Presentation only: nothing here touches scoring or analytics.
"""
from __future__ import annotations

import html

import plotly.graph_objects as go
import plotly.io as pio

import os

# name -> tokens. Pick one with the SI_THEME environment variable (or Streamlit secret); default "glass".
PALETTES: dict[str, dict[str, str]] = {
    "glass": dict(label="Ocean glass", base="light", navy="#082743", mid="#135577",
                  primary="#006d91", dark="#004d73", soft="#159573", accent="#ca6516",
                  bg="#dbeefa", card="#f2faff", ink="#09243c", muted="#38566b", border="#bad5e6",
                  sky="#356ade", red="#b42a42", green="#05715b", note_bg="#e9f8ff",
                  note_fg="#23455c", note_bd="#a3cddc", hero_sub="#daefff"),
    "banking": dict(label="Luxury Investment Banking", base="dark", navy="#07121F", mid="#18334A",
                    primary="#D6B77D", dark="#BD985A", soft="#86BBAE", accent="#E3997A",
                    bg="#091522", card="#102338", ink="#F6F1E7", muted="#AFBDCA", border="#2B4054",
                    sky="#88AFD4", red="#EB9587", green="#87C8AC", note_bg="#122337",
                    note_fg="#C6CFD9", note_bd="#34495A", hero_sub="#CBD5DE", on_primary="#091522"),
    "noir": dict(label="Noir & yellow (dark)", base="dark", navy="#0A0A0A", mid="#1A1A1A", primary="#FFD60A", dark="#E6BE00", soft="#FFE766",
                 accent="#FFD60A", bg="#0A0A0A", card="#141414", ink="#F5F5F5", muted="#9A9A9A", border="#262626", sky="#6D8BFF",
                 red="#FF6B57", green="#4ADE80", note_bg="#241F0A", note_fg="#FFE766", note_bd="#5C4F12", hero_sub="#C9C9C9", on_primary="#111111"),
    "indigo": dict(label="Indigo night (dark)", base="dark", navy="#070B26", mid="#1B2260", primary="#7C5CFF", dark="#5B3FE0", soft="#B8A8FF",
                   accent="#F5B73B", bg="#0B1030", card="#131A44", ink="#EEF0FF", muted="#A5AEDB", border="#252E66", sky="#4F8DFF",
                   red="#F87171", green="#34D399", note_bg="#2A2310", note_fg="#FCD34D", note_bd="#5C4A12", hero_sub="#B9C2EA"),
    "roadmap": dict(label="Roadmap (light)", base="light", navy="#14274A", mid="#3769A8", primary="#168C83", dark="#0F6F68", soft="#9BD3CE",
                    accent="#D97706", bg="#F5F7FA", card="#FFFFFF", ink="#14274A", muted="#4B5C75", border="#DDE3EC", sky="#3769A8",
                    red="#B91C1C", green="#15803D", note_bg="#FFFBEB", note_fg="#78350F", note_bd="#FDE68A", hero_sub="#D3DEEE"),
    "roadmap_dark": dict(label="Roadmap (dark)", base="dark", navy="#0B1424", mid="#2B4F80", primary="#2FB5A9", dark="#168C83", soft="#7FD6CC",
                         accent="#FBBF24", bg="#101B2D", card="#19283D", ink="#E6ECF5", muted="#9FB0C8", border="#2A3B55", sky="#6C9BD6",
                         red="#F87171", green="#4ADE80", note_bg="#2A2310", note_fg="#FCD34D", note_bd="#5C4A12", hero_sub="#B6C6DE"),
    "ocean": dict(label="Ocean teal", base="light", navy="#0B1F3A", mid="#12385F", primary="#0F766E", dark="#115E59", soft="#99D6CF",
                  accent="#D97706", bg="#F5F7FA", card="#FFFFFF", ink="#0F172A", muted="#475569", border="#E2E8F0", sky="#38BDF8",
                  red="#B91C1C", green="#15803D", note_bg="#FFFBEB", note_fg="#78350F", note_bd="#FDE68A", hero_sub="#CBD5E1"),
    "midnight": dict(label="Midnight (dark)", base="dark", navy="#0A1020", mid="#16254A", primary="#38BDF8", dark="#0369A1", soft="#7DD3FC",
                     accent="#FBBF24", bg="#0B1220", card="#121B30", ink="#E5EAF3", muted="#94A3B8", border="#23304D", sky="#7DD3FC",
                     red="#F87171", green="#4ADE80", note_bg="#2A2310", note_fg="#FCD34D", note_bd="#5C4A12", hero_sub="#B6C2D9"),
    "royal": dict(label="Royal blue & gold", base="light", navy="#0B1B4B", mid="#1E3A8A", primary="#1D4ED8", dark="#1E40AF", soft="#BFD3FB",
                  accent="#B7791F", bg="#F4F6FC", card="#FFFFFF", ink="#0F1B3D", muted="#475A85", border="#DDE3F3", sky="#60A5FA",
                  red="#B91C1C", green="#15803D", note_bg="#FFF8E6", note_fg="#7A5200", note_bd="#F4DC9A", hero_sub="#CBD6F2"),
    "forest": dict(label="Forest & ivory", base="light", navy="#16301F", mid="#24523A", primary="#2F6F4E", dark="#245A3E", soft="#B7D8C4",
                   accent="#B7791F", bg="#FAF7F0", card="#FFFFFF", ink="#1B2A20", muted="#51635A", border="#E6E0D0", sky="#6BB6A0",
                   red="#B3261E", green="#2F6F4E", note_bg="#FFF6E0", note_fg="#6B4A00", note_bd="#EBD49A", hero_sub="#D3E3D8"),
    "violet": dict(label="Violet", base="light", navy="#24104F", mid="#4C1D95", primary="#7C3AED", dark="#6D28D9", soft="#D6C4FA",
                   accent="#D97706", bg="#F7F5FC", card="#FFFFFF", ink="#1E1637", muted="#5B5378", border="#E5E0F3", sky="#A78BFA",
                   red="#B91C1C", green="#15803D", note_bg="#FFF8EC", note_fg="#7A4A00", note_bd="#F4D9A4", hero_sub="#D9D0F0"),
    "sunset": dict(label="Sunset coral", base="light", navy="#3A1B2B", mid="#7A2E3F", primary="#E4572E", dark="#C2410C", soft="#F8C4B0",
                   accent="#0F766E", bg="#FFF8F4", card="#FFFFFF", ink="#2A1A1F", muted="#6B5560", border="#F1E1DA", sky="#F59E7B",
                   red="#B91C1C", green="#15803D", note_bg="#FFF3E0", note_fg="#7C3A00", note_bd="#F5D5A5", hero_sub="#F0D5D0"),
}
def use(name: str) -> None:
    """Switch the active palette: rebinds the colour constants and rebuilds the stylesheet."""
    global NAME, P, NAVY, INK, TEAL, TEAL_DARK, TEAL_LIGHT, SKY, AMBER, RED, GREEN, SLATE, GRID, BORDER, MUTED, CARD, BG, COLORWAY, LEVEL_COLOURS, CSS
    NAME = name if name in PALETTES else "banking"
    P = PALETTES[NAME]
    NAVY, INK, TEAL, TEAL_DARK = P["navy"], P["ink"], P["primary"], P["dark"]     # TEAL = the theme's primary colour
    TEAL_LIGHT, SKY, AMBER, RED, GREEN, SLATE = P["soft"], P["sky"], P["accent"], P["red"], P["green"], "#64748B"
    GRID, BORDER, MUTED, CARD, BG = P["border"], P["border"], P["muted"], P["card"], P["bg"]
    COLORWAY = [TEAL, AMBER, "#1E3A8A" if P["base"] == "light" else "#A78BFA", SKY, RED, SLATE]
    if NAME == "banking":
        COLORWAY = [TEAL, SKY, TEAL_LIGHT, AMBER, "#BAA9CE", "#D7DDE5"]
    LEVEL_COLOURS = {"Low": SKY, "Moderate": TEAL, "High": AMBER}

    CSS = f"""
    <style>
    html, body, [class*="css"], .stApp {{ font-family: 'Inter', system-ui, sans-serif; color: {INK}; }}
    .stApp {{ background: {BG}; }}
    .block-container {{ max-width: 1280px; padding-top: 1.2rem; padding-bottom: 4rem; }}
    #MainMenu, footer {{ visibility: hidden; }}
    header[data-testid="stHeader"] {{ background: transparent; }}

    /* hero */
    .si-hero {{ background: linear-gradient(120deg, {NAVY} 0%, {P['mid']} 55%, {TEAL_DARK} 100%); color: #fff; border-radius: 20px;
      padding: 28px 32px; margin: 0 0 14px 0; box-shadow: 0 10px 30px rgba(11,31,58,.18); }}
    .si-hero h1 {{ color: #fff; font-size: 2rem; font-weight: 700; margin: 0 0 6px 0; letter-spacing: -.02em; padding: 0; }}
    .si-hero p {{ color: {P['hero_sub']}; margin: 0 0 14px 0; font-size: 1rem; }}
    .si-badge {{ display: inline-block; background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.22); color: #E2E8F0;
      padding: 4px 12px; border-radius: 999px; font-size: .78rem; margin: 0 8px 6px 0; }}
    .si-note {{ background: {P['note_bg']}; border: 1px solid {P['note_bd']}; color: {P['note_fg']}; border-radius: 12px; padding: 10px 14px; font-size: .84rem; margin-bottom: 14px; }}

    /* tabs: wrap onto several rows instead of hiding the last ones */
    [role="tablist"] {{ gap: 4px 20px !important; padding-bottom: 0; flex-wrap: wrap !important; overflow: visible !important; border-bottom: 1px solid {BORDER}; }}
    button[role="tab"] {{ border-radius: 10px 10px 0 0; padding: 8px 14px !important; margin: 0 !important; font-weight: 500; color: {MUTED}; border-bottom: 3px solid transparent; }}
    button[role="tab"][aria-selected="true"] {{ color: {TEAL}; font-weight: 600; background: {CARD}; border-bottom: 3px solid {TEAL}; }}
    button[role="tab"]:hover {{ color: {TEAL}; background: rgba(15,118,110,.06); }}
    [role="tablist"] > div:not([role="tab"]), div[data-baseweb="tab-highlight"], div[data-baseweb="tab-border"] {{ display: none !important; }}

    /* headings */
    h2, h3 {{ letter-spacing: -.01em; font-weight: 650; }}
    h2 {{ margin-top: .4rem; }}

    /* cards: metrics, expanders, tables, inputs, alerts */
    div[data-testid="stMetric"] {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; padding: 14px 16px; box-shadow: 0 1px 2px rgba(15,23,42,.04); }}
    details, div[data-testid="stExpander"] {{ border-radius: 14px !important; border: 1px solid {BORDER} !important; background: {CARD}; }}
    div[data-testid="stDataFrame"], div[data-testid="stTable"] {{ border-radius: 12px; overflow: hidden; border: 1px solid {BORDER}; }}
    div[data-testid="stAlert"] {{ border-radius: 12px; }}
    div[data-baseweb="input"], div[data-baseweb="select"] > div, div[data-baseweb="textarea"] {{ border-radius: 10px !important; }}
    .stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] > button {{ border-radius: 10px; font-weight: 600; border: 1px solid {BORDER}; }}
    .stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] > button[kind="primary"] {{ background: {TEAL}; border-color: {TEAL}; color: #fff; }}
    .stButton > button:hover, .stDownloadButton > button:hover {{ border-color: {TEAL}; color: {TEAL}; }}
    div[data-testid="stProgress"] > div > div > div {{ background-color: {TEAL}; }}

    /* score cards */
    .si-cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin: 6px 0 18px 0; }}
    .si-card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 16px; padding: 16px 18px; box-shadow: 0 1px 3px rgba(15,23,42,.05); }}
    .si-card.hero {{ background: linear-gradient(135deg, {TEAL} 0%, {TEAL_DARK} 100%); color: #fff; border: none; }}
    .si-card.hero .val {{ color: #fff; }}
    .si-card .lab {{ font-size: .8rem; color: {MUTED}; font-weight: 500; text-transform: uppercase; letter-spacing: .04em; }}
    .si-card.hero .lab, .si-card.hero .sub {{ color: rgba(255,255,255,.82); }}
    .si-card .val {{ color: {INK}; font-size: 2.1rem; font-weight: 700; line-height: 1.15; margin: 4px 0 2px 0; }}
    .si-card .pill {{ display: inline-block; font-size: .78rem; font-weight: 600; padding: 2px 10px; border-radius: 999px; color: #fff; }}
    .si-card .bar {{ height: 6px; background: {GRID}; border-radius: 999px; margin: 10px 0 6px 0; overflow: hidden; }}
    .si-card.hero .bar {{ background: rgba(255,255,255,.25); }}
    .si-card .bar > span {{ display: block; height: 100%; border-radius: 999px; }}
    .si-card .sub {{ font-size: .78rem; color: {MUTED}; }}
    @media (max-width: 640px) {{ .si-hero {{ padding: 20px; }} .si-hero h1 {{ font-size: 1.5rem; }} }}
    </style>
    """


NAME = os.environ.get("SI_THEME", "glass")
use(NAME)


def register_plotly_template() -> None:
    pio.templates["si"] = go.layout.Template(layout=dict(
        colorway=COLORWAY, font=dict(family="Inter, system-ui, sans-serif", color=INK, size=13),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", title=dict(font=dict(size=16, color=INK), x=0.0),
        xaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID), yaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0), hoverlabel=dict(font=dict(family="Inter")),
        margin=dict(l=40, r=20, t=50, b=40)))
    pio.templates.default = "si"


def apply(st, name: str | None = None) -> None:
    """Inject the stylesheet and make the Plotly template the default. Call once, right after set_page_config.

    name=None uses SI_THEME or the default "glass"."""
    chosen = name or os.environ.get("SI_THEME", "glass")
    use(chosen)
    register_plotly_template()
    st.html(CSS)
    st.html(extra_css())
    if NAME == "banking":
        from .banking import BANKING_CSS
        st.html(BANKING_CSS)
    st.html(workspace_css())
    if NAME == "glass":
        from .ocean import STYLE
        st.html(STYLE)
    elif P["base"] == "dark":
        st.html(f"""<style>.stApp, .stApp [data-testid="stMain"] {{color:{INK}}}
        .stApp [data-testid="stMain"] :is(h1,h2,h3,h4,label,p,summary) {{color:inherit}}
        .stApp [data-testid="stMain"] :is([data-baseweb],button,[data-testid="stAlert"]) {{color:#102941}}
        .stApp [data-testid="stMain"] button[kind="primary"] {{color:{P.get('on_primary','#fff')}}}
        </style>""")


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
        colour = "#FFFFFF" if it.get("hero") else LEVEL_COLOURS.get(it["level"], TEAL)
        pill_bg = "rgba(255,255,255,.22)" if it.get("hero") else LEVEL_COLOURS.get(it["level"], TEAL)
        sub = f'<div class="sub">{html.escape(it["sub"])}</div>' if it.get("sub") else ""
        ico = f'<div class="ico">{it["icon"]}</div>' if it.get("icon") else ""
        cards.append(
            f'<div class="si-card{" hero" if it.get("hero") else ""}">{ico}<div class="lab">{html.escape(it["label"])}</div>'
            f'<div class="val">{score:.0f}</div><span class="pill" style="background:{pill_bg}">{html.escape(str(it["level"]))}</span>'
            f'<div class="bar"><span style="width:{score:.0f}%;background:{colour}"></span></div>{sub}</div>')
    return f'<div class="si-cards">{"".join(cards)}</div>'


def extra_css() -> str:
    """Sidebar navigation, step header, radio cards, landing hero and dashboard widgets (uses the active palette)."""
    dark = P["base"] == "dark"
    ON = P.get("on_primary", "#FFFFFF")
    side_bg = f"linear-gradient(180deg, {NAVY} 0%, {P['mid']} 160%)" if dark else f"linear-gradient(180deg, {CARD} 0%, {BG} 100%)"
    return f"""<style>
.stApp {{ background: {('radial-gradient(1200px 600px at 80% -10%, ' + P['mid'] + ' 0%, ' + BG + ' 55%)') if dark else BG}; }}
section[data-testid="stSidebar"] {{ background: {side_bg}; border-right: 1px solid {BORDER}; }}
section[data-testid="stSidebar"] .block-container {{ padding-top: 1rem; }}
.si-brand {{ display:flex; align-items:center; gap:10px; padding: 6px 4px 14px 4px; }}
.si-logo {{ width:38px; height:38px; border-radius:11px; background: linear-gradient(135deg, {SKY}, {TEAL}); display:flex; align-items:center; justify-content:center; font-size:20px; }}
.si-brand b {{ display:block; color:{INK}; font-size:1rem; line-height:1.15; }}
.si-brand span {{ color:{MUTED}; font-size:.72rem; }}
/* radio options: sidebar nav list, and cards in the main area (React-Aria radios expose data-selected) */
label[data-testid="stRadioOption"] > div > div:first-child {{ display:none; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] {{ width:100%; padding: 10px 14px; border-radius: 12px; border: 1px solid transparent; cursor:pointer; margin: 0 0 4px 0; background: transparent; box-shadow:none; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:hover {{ background: {TEAL}24; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] {{ background: linear-gradient(90deg, {TEAL}, {TEAL_DARK}); border-color: {TEAL}; box-shadow: 0 6px 18px {TEAL}40; }}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] p {{ color:{ON} !important; font-weight:600; }}
.si-side-card {{ margin-top:18px; padding:14px; border-radius:14px; background: {TEAL}1A; border:1px solid {BORDER}; color:{INK}; font-size:.85rem; }}
.si-side-card small {{ color:{MUTED}; display:block; margin-top:6px; }}
label[data-testid="stRadioOption"] {{ background:{CARD}; border:1px solid {BORDER}; border-radius:14px; padding:12px 18px; margin: 2px 8px 8px 0; transition: all .12s; cursor:pointer; }}
label[data-testid="stRadioOption"]:hover {{ border-color:{TEAL}; }}
label[data-testid="stRadioOption"][data-selected="true"] {{ border-color:{TEAL}; box-shadow: 0 0 0 2px {TEAL}66 inset; background: {TEAL}26; }}
/* step header */
.si-step {{ display:flex; justify-content:space-between; color:{MUTED}; font-size:.85rem; margin-bottom:6px; }}
.si-title {{ display:flex; align-items:center; gap:12px; font-size:1.7rem; font-weight:700; color:{INK}; margin: 6px 0 2px 0; }}
.si-title .ic {{ width:44px; height:44px; border-radius:14px; background:{TEAL}33; display:flex; align-items:center; justify-content:center; font-size:22px; }}
/* landing hero */
.si-land {{ display:grid; grid-template-columns: 1.1fr 1fr; gap:24px; align-items:center; padding: 18px 6px 8px 6px; }}
.si-land h1 {{ font-size:3rem; line-height:1.05; letter-spacing:-.03em; margin:0 0 14px 0; padding:0; color:{INK}; }}
.si-land h1 em {{ font-style:normal; background: linear-gradient(90deg, {TEAL}, {SKY}); -webkit-background-clip:text; background-clip:text; color:transparent; }}
.si-land p {{ color:{MUTED}; font-size:1.05rem; max-width:34rem; }}
.si-land ul {{ list-style:none; padding:0; margin:14px 0; color:{INK}; }}
.si-land li:before {{ content:"✔"; color:{SKY}; margin-right:10px; }}
@media (max-width: 900px) {{ .si-land {{ grid-template-columns: 1fr; }} .si-land h1 {{ font-size:2.1rem; }} }}
/* score cards with icon */
.si-cards .si-card .ico {{ float:right; width:44px; height:44px; border-radius:12px; background:{TEAL}2B; display:flex; align-items:center; justify-content:center; font-size:22px; }}
.si-hello {{ font-size:2rem; font-weight:700; color:{INK}; margin:0; }}
.si-hello span {{ color:{TEAL}; }}
.si-pill {{ display:inline-block; padding:4px 14px; border-radius:999px; font-size:.82rem; font-weight:600; background:{GREEN}33; color:{GREEN}; border:1px solid {GREEN}66; }}
.si-panel {{ background:{CARD}; border:1px solid {BORDER}; border-radius:16px; padding:18px 20px; margin-bottom:14px; }}
.si-panel h4 {{ margin:0 0 8px 0; color:{INK}; }}
.si-check {{ list-style:none; padding:0; margin:0; }}
.si-check li {{ padding:6px 0; color:{INK}; }}
.si-check li:before {{ content:"✔"; display:inline-block; width:22px; height:22px; line-height:22px; text-align:center; border-radius:50%; background:{GREEN}; color:#fff; font-size:.72rem; margin-right:10px; }}
.stButton > button[kind="primary"] {{ background: linear-gradient(90deg, {TEAL}, {TEAL_DARK}); color:{ON}; border:none; padding: .55rem 1.3rem; box-shadow: 0 6px 18px {TEAL}40; font-weight:600; }}
.stButton > button[kind="primary"] p {{ color:{ON}; }}
/* risk summary card, five risk-tier cards and the category risk table */
.si-sum {{ border-radius:22px; padding:22px 24px; background: radial-gradient(420px 300px at 0% 0%, {TEAL}30 0%, {CARD} 70%); border:1px solid {BORDER}; height:100%; }}
.si-sum .k {{ color:{TEAL}; font-weight:600; font-size:.9rem; }}
.si-sum h3 {{ margin:8px 0 6px 0; color:{INK}; font-size:1.5rem; line-height:1.2; padding:0; }}
.si-sum .big {{ font-size:3.4rem; font-weight:700; color:{INK}; line-height:1; margin:18px 0 2px 0; }}
.si-sum .big small {{ font-size:1.4rem; color:{MUTED}; font-weight:500; }}
.si-sum .rec {{ margin-top:14px; font-size:.9rem; color:{MUTED}; }}
.si-sum .rec b {{ color:{TEAL}; }}
.si-tiers {{ display:grid; grid-template-columns: repeat(5, 1fr); gap:12px; }}
.si-tier {{ border-radius:18px; padding:14px 14px 12px 14px; min-height:230px; display:flex; flex-direction:column; justify-content:space-between;
  border:1px solid var(--c); background: linear-gradient(180deg, color-mix(in srgb, var(--c) 18%, transparent) 0%, {CARD} 70%); }}
.si-tier .t {{ color:var(--c); font-size:.85rem; font-weight:600; }}
.si-tier .n {{ color:{INK}; font-size:.8rem; }}
.si-tier .n i {{ display:inline-block; width:7px; height:7px; border-radius:50%; background:var(--c); margin-right:6px; }}
.si-tier .p {{ color:{INK}; font-size:2rem; font-weight:700; line-height:1.1; }}
.si-tier .m {{ color:{MUTED}; font-size:.74rem; }}
@media (max-width: 900px) {{ .si-tiers {{ grid-template-columns: repeat(2, 1fr); }} }}
.si-tbl {{ width:100%; border-collapse:separate; border-spacing:0 8px; }}
.si-tbl th {{ text-align:left; color:{MUTED}; font-size:.78rem; font-weight:500; padding:0 14px; }}
.si-tbl td {{ background:{CARD}; padding:14px; color:{INK}; font-size:.9rem; vertical-align:middle; }}
.si-tbl td:first-child {{ border-radius:12px 0 0 12px; font-weight:600; }}
.si-tbl td:last-child {{ border-radius:0 12px 12px 0; }}
.si-tbl .dot {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:8px; }}
.si-tbl .wbar {{ display:inline-block; height:6px; border-radius:999px; background:{TEAL}; vertical-align:middle; margin-right:8px; }}
.si-tbl .sub {{ color:{MUTED}; font-size:.78rem; font-weight:400; }}
</style>"""


def brand_html() -> str:
    if NAME == "banking":
        return ('<div class="ib-brand"><div class="ib-seal">SI</div><div>Smart Investor'
                '<small>Risk Profile</small></div></div>')
    return '<div class="si-brand"><div class="si-logo">📈</div><div><b>Smart Investor<br>Risk Profile</b></div></div>'


def landing_html() -> str:
    if NAME == "banking":
        from .banking import landing
        return landing()
    bars = "".join(f'<g transform="translate({40 + i * 62},{250 - h})">' + "".join(
        f'<ellipse cx="26" cy="{j * 11}" rx="26" ry="8" fill="#E7A93A" stroke="#8A5A10" stroke-width="1.5"/>' for j in range(h // 11)) + "</g>"
        for i, h in enumerate([33, 55, 88, 121, 154]))
    svg = (f'<svg viewBox="0 0 400 280" width="100%" role="img" aria-label="Rising stacks of coins with an upward arrow"><defs>'
           f'<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="{TEAL}"/><stop offset="1" stop-color="{SKY}"/></linearGradient></defs>'
           f'{bars}<path d="M30 200 L130 150 L200 160 L330 60" fill="none" stroke="url(#g)" stroke-width="7" stroke-linecap="round"/>'
           f'<path d="M300 52 L340 52 L340 92" fill="none" stroke="url(#g)" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    return ('<div class="si-land"><div><h1>Know Your Risk.<br><em>Invest Smarter.</em></h1>'
            '<p>A complete analysis of your risk tolerance, capacity and financial goals to build a personalised, educational investment strategy.</p>'
            '<ul><li>Understand your risk profile</li><li>See what your goal needs, and what you can bear</li><li>Plan a wealthier future (no returns are promised)</li></ul></div>'
            f'<div>{svg}</div></div>')


def gauge_fig(score: float, label: str = "Overall risk score"):
    fig = go.Figure(go.Indicator(mode="gauge+number", value=float(score), number=dict(suffix=" / 100", font=dict(size=34, color=INK)),
                                 gauge=dict(axis=dict(range=[0, 100], tickcolor=MUTED), bar=dict(color=INK, thickness=0.18), bgcolor="rgba(0,0,0,0)", borderwidth=0,
                                            steps=[dict(range=[0, 35], color=SKY), dict(range=[35, 65], color=TEAL), dict(range=[65, 100], color=AMBER)])))
    fig.update_layout(height=250, margin=dict(t=30, b=0, l=30, r=45), annotations=[dict(text=label, x=0.5, y=0.0, showarrow=False, font=dict(color=MUTED))])
    return fig


def tint(alpha: float) -> str:
    r, g, b = (int(TEAL[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{alpha})"


def radar_fig(values: dict[str, float]):
    names, vals = list(values), list(values.values())
    fig = go.Figure(go.Scatterpolar(r=vals + vals[:1], theta=names + names[:1], fill="toself", line=dict(color=TEAL), fillcolor=tint(.24)))
    fig.update_layout(height=330, polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(range=[0, 100], gridcolor=GRID, tickfont=dict(size=9)),
                      angularaxis=dict(gridcolor=GRID)), showlegend=False, margin=dict(t=30, b=30, l=50, r=50))
    return fig


# ------------------------------------------------------------------ risk tiers (category risk overview)
TIERS = [("Very Low Risk", "#87C8AC"), ("Low Risk", "#88AFD4"), ("Medium Risk", "#D6B77D"), ("Medium-High Risk", "#E3997A"), ("High Risk", "#EB9587")]
# indicative risk tier of each fund category (key in funds_catalog.CATEGORIES); educational, not a rating
TIER_OF = {"liquid": 0, "short_duration": 1, "banking_psu": 1, "equity_savings": 1, "corporate_bond": 1, "conservative_hybrid": 1,
           "gilt": 2, "balanced_advantage": 2, "nifty50": 3, "flexi": 3, "large_mid": 3, "elss": 3, "aggressive_hybrid": 3, "midcap": 4, "smallcap": 4}


def tier_index(category_name: str) -> int:
    from .funds_catalog import CATEGORIES
    for key, c in CATEGORIES.items():
        if c.name == category_name:
            return TIER_OF.get(key, 2)
    return 2


def tiers_html(df) -> str:
    """Five risk-tier cards from a shortlist table (Category, Portfolio weight)."""
    w, n = [0.0] * 5, [0] * 5
    for _, r in df.iterrows():
        i = tier_index(r["Category"])
        w[i] += float(r["Portfolio weight"]); n[i] += 1
    cards = "".join(f'<div class="si-tier" style="--c:{c}"><div class="t">{name}</div><div><div class="n"><i></i>{["Cash / liquid","Debt & conservative hybrid","Balanced / gilt","Large-cap & diversified equity","Mid & small-cap equity"][k]}</div>'
                    f'<div class="p">{w[k]:.0%}</div><div class="m">{n[k]} categor{"y" if n[k] == 1 else "ies"}</div></div></div>' for k, (name, c) in enumerate(TIERS))
    return f'<div class="si-tiers">{cards}</div>'


def summary_html(profile: str, score: float, text: str, provisional: bool = False) -> str:
    return (f'<div class="si-sum"><div class="k">✦ Risk summary</div><h3>Your portfolio ceiling is {profile}' + (" (provisional)" if provisional else "") + '</h3>'
            f'<div class="big">{score / 10:.1f}<small> / 10</small></div><div class="m" style="color:{MUTED}">Overall risk score (lower of capacity and tolerance)</div>'
            f'<div class="rec"><b>Note:</b> {text}</div></div>')


def category_table_html(df) -> str:
    rows = ""
    top = max(float(df["Portfolio weight"].max()), 1e-9)
    for _, r in df.iterrows():
        i = tier_index(r["Category"]); name, c = TIERS[i]
        wv = float(r["Portfolio weight"])
        rows += (f'<tr><td>{r["Category"]}<div class="sub">{r["Sleeve"]}</div></td><td style="color:{c}"><span class="dot" style="background:{c}"></span>{name}</td>'
                 f'<td><span class="wbar" style="width:{max(4, int(70 * wv / top))}px"></span>{wv:.1%}</td><td>{r["Role"]}</td></tr>')
    return f'<table class="si-tbl"><tr><th>Category</th><th>Indicative risk tier</th><th>Portfolio weight</th><th>Role</th></tr>{rows}</table>'


def workspace_css():
    return f"""<style>
    .si-hello {{padding:0}}
    .ib-cover {{margin-bottom:1rem}}
    .stApp [data-testid="stSidebar"] .stButton button > div {{width:100%;text-align:left}}
    .stApp [data-testid="stSidebar"] .stButton button p {{text-align:left}}
    .stApp [data-testid="stMainBlockContainer"] {{
        max-width: 1160px; padding: 4rem clamp(1.25rem,4vw,4rem) 5rem;
    }}
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{gap:.45rem}}
    .stApp [data-testid="stSidebar"] .stButton button {{
        background:transparent; border:0; border-left:2px solid transparent;
        padding:.55rem .85rem; justify-content:flex-start; box-shadow:none;
    }}
    .stApp [data-testid="stSidebar"] .stButton button p {{color:{INK}; font-size:.95rem}}
    .stApp [data-testid="stSidebar"] .stButton button:hover,
    .stApp [data-testid="stSidebar"] .stButton button[kind="primary"] {{
        background:{TEAL}18; border-left-color:{TEAL}
    }}
    .stApp [data-testid="stSidebar"] .stButton button[kind="primary"] p {{color:{TEAL}}}
    .stApp [data-testid="stSidebar"] .st-key-subnav .stButton button {{
        padding:.25rem .6rem .25rem 1.8rem; background:transparent;
        border:0; min-height:2rem;
    }}
    .stApp [data-testid="stSidebar"] .st-key-subnav button p {{font-size:.86rem;color:{MUTED}}}
    .stApp [data-testid="stSidebar"] .st-key-subnav button:hover p {{color:{TEAL}}}
    .stApp [data-testid="stMain"] label[data-testid="stRadioOption"] {{
        padding:.45rem .8rem; margin:0; box-shadow:none;
    }}
    @media(max-width:700px) {{
        .stApp .si-cards {{grid-template-columns:1fr;gap:.5rem}}
        .stApp .si-card {{padding:12px}}
        .stApp .si-title {{font-size:1.32rem}}
        .stApp [role="tablist"] {{gap:2px !important}}
        .stApp button[role="tab"] {{padding:6px !important}}
    }}
    </style>"""
