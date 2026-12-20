"""Luxury Investment Banking layout and decorative engraving."""

def landing() -> str:
    columns = "".join(
        f'<g transform="translate({x} 133)"><path d="M-15 0H15V5H-15Z M-12 8H12L10 14H-10Z '
        'M-9 16H9L11 114H-11Z M-13 117H13V122H-13Z M-16 125H16V130H-16Z"/>'
        + "".join(f'<path d="M{i} 18V112"/>' for i in range(-6, 7, 3)) + '</g>'
        for x in range(90, 361, 54)
    )
    rays = "".join(f'<path transform="rotate({i} 225 181)" d="M225 6V23"/>' for i in range(-78, 79, 3))
    art = ('<svg viewBox="0 0 450 320" width="100%" aria-hidden="true" fill="none" stroke="currentColor">'
           '<g opacity=".46"><circle cx="225" cy="181" r="154"/>' + rays + '</g>'
           '<path fill="#102338" d="M54 110L225 42L396 110Z M62 114H388V129H62Z"/>'
           '<path d="M82 104L225 49L368 104Z M62 121H388 M47 295H403 M25 301H425"/>'
           '<circle cx="225" cy="81" r="15"/><path d="M225 69L232 81L225 93L218 81Z"/>'
           + columns + '<path d="M65 267H385V274H65Z M56 277H394V284H56Z M44 287H406V294H44Z"/></svg>')
    return ('<div class="ib-cover"><div><div class="ib-label">Investor risk assessment</div>'
            '<h1>How much risk<br><em>fits your goals?</em></h1>'
            '<p>Compare the losses you feel comfortable with against what your finances can absorb. '
            'Then see what it would take to reach your goal.</p>'
            '<div class="ib-meta">25 questions &nbsp; / &nbsp; 5 steps &nbsp; / &nbsp; Personal report</div>'
            '</div><div class="ib-art">' + art + '</div></div>')


BANKING_CSS = """<style>
.stApp {--gold:#D6B77D;--ivory:#F6F1E7;--line:#2B4054;--serif:Georgia,"Times New Roman",serif;
  background:#091522;font-variant-numeric:tabular-nums}
.stApp .block-container {padding-top:3.6rem}
section[data-testid="stSidebar"] {background:#07121F}
.ib-brand {display:flex;align-items:center;gap:14px;font:1.45rem var(--serif);color:var(--ivory);
  padding:0 0 22px;border-bottom:1px solid var(--line);margin-bottom:4px}
.ib-seal {border:1px solid var(--gold);outline:1px solid #D6B77D66;outline-offset:3px;
  color:var(--gold);width:40px;height:44px;text-align:center;line-height:44px}
.ib-brand small,.ib-label,.ib-meta,.si-card .lab,.si-sum .k {
  display:block;font:600 .71rem/1.6 system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--gold)}
.ib-brand small {margin-top:4px;letter-spacing:.24em;font-size:.62rem}
section[data-testid="stSidebar"] [role="radiogroup"] {gap:2px}
section[data-testid="stSidebar"] [role="radiogroup"] label {
  border:0;border-left:2px solid transparent;border-radius:0;margin:0;padding:7px 12px;width:100%}
section[data-testid="stSidebar"] [role="radiogroup"] label p {font-size:.91rem;color:#BECDDB}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked),
section[data-testid="stSidebar"] [role="radiogroup"] label[data-selected="true"] {
  background:linear-gradient(90deg,#D6B77D20,transparent);box-shadow:none;border-color:var(--gold)}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p,
section[data-testid="stSidebar"] [role="radiogroup"] label[data-selected="true"] p {color:var(--gold)!important}
section[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child:has(+ div) {display:none}
[role="radiogroup"] label:focus-within {outline:1px solid var(--gold)}
.si-side-card {background:transparent;border:0;border-top:1px solid var(--line);padding:18px 0;border-radius:0}
.ib-cover {display:grid;grid-template-columns:1.25fr 1fr;gap:3%;align-items:center;padding:clamp(22px,4vw,58px);
  background:linear-gradient(115deg,#0D2033,#132B42);border:1px solid #35485A;border-top:2px solid var(--gold)}
.ib-art {color:var(--gold);line-height:0}
.ib-cover h1,.stApp .si-hello,.stApp .si-title,.stApp h2,.stApp h3,.stApp h4,.si-card .val,.si-sum .big,.si-tier .p {
  font-family:var(--serif);font-weight:400;letter-spacing:-.022em;color:var(--ivory)}
.ib-cover h1 {font-size:clamp(2.45rem,4.5vw,4.35rem);line-height:1.07;padding:0;margin:22px 0}
.ib-cover em {color:var(--gold)}
.ib-cover p {color:#CBD5DE;line-height:1.65;max-width:31rem;font-size:1rem}
.ib-meta {border-top:1px solid #D6B77D40;margin-top:23px;padding-top:16px;font-size:.65rem;letter-spacing:.1em}
.si-step {flex-wrap:wrap;gap:6px;border-bottom:1px solid var(--line);padding-bottom:12px;font-size:.8rem}
.si-step span:first-child {color:var(--gold)}
.stApp .si-hello {font-size:clamp(2rem,3vw,2.8rem);line-height:1.17}
.si-title .ic {border-radius:0;background:transparent;border:1px solid #D6B77D66;color:var(--gold);flex-shrink:0}
.stApp :is(.si-panel,.si-tier,.si-sum,.si-card,.si-note,.si-pill,.si-card .pill,button[role="tab"],
[data-testid="stMetric"],[data-testid="stAlert"],[data-testid="stDataFrame"],details,[data-testid="stExpander"],
[data-baseweb="input"],[data-baseweb="select"]>div,[data-testid="stRadioOption"],.stButton button,.stDownloadButton button) {
  border-radius:4px!important;box-shadow:none}
.stApp .stButton button[kind="primary"],.stApp .stDownloadButton button[kind="primary"] {
  color:#091522;background:var(--gold);border:1px solid var(--gold);padding:.65rem 1.6rem}
.stApp :is(.stButton,.stDownloadButton) button[kind="primary"]:hover {background:#ECD1A0}
.stApp :is(.stButton,.stDownloadButton) button[kind="primary"] p {color:#091522;font-weight:600}
.stApp [data-testid="stMetric"],.si-card {border-top:2px solid #A68D64}
.stApp [data-testid="stMetricValue"] {color:var(--ivory);font:2rem var(--serif)}
.si-card .pill {color:#091522}
.si-card .bar {height:3px}
.si-sum {background:linear-gradient(120deg,#142D44,#102338)}
.si-sum .big {color:var(--gold)}
.si-tier {border:1px solid var(--line);border-top:2px solid var(--c);background:#102338;min-height:180px}
.si-tbl {display:block;overflow-x:auto}
.si-tbl td {min-width:130px}
@media(max-width:960px){.ib-cover{grid-template-columns:1fr}.ib-art{display:none}.si-tiers{grid-template-columns:repeat(2,1fr)}}
@media(max-width:520px){.ib-cover h1{font-size:2.1rem}.ib-meta{letter-spacing:.04em}.si-tier{padding:10px}.si-tier .p{font-size:1.5rem}}
</style>"""
