"""Ocean glass navigation and investment overview."""
from html import escape
from .allocation import allocation_for, DEFAULT_ASSUMPTIONS
from .goal import assess_goal
from .questionnaire import InvestorInputs
from .risk_engine import assess, future_value
from .samples import BRIEF_EXAMPLES

STYLE = """<style>
.stApp {background:radial-gradient(ellipse at 12% 2%,#078ca7,transparent 44%),
 radial-gradient(ellipse at 78% 108%,#15bbbd,transparent 50%),
 linear-gradient(127deg,#061930 27%,#144a84 80%,#0d7898);background-attachment:fixed}
.stApp [data-testid=stSidebar] {background:linear-gradient(155deg,#074c6699,#081d37db 60%,#143959dd);
 border:1px solid #ffffff35;box-shadow:0 12px 44px #001a3833;backdrop-filter:blur(22px)}
.stApp [data-testid=stSidebar] [data-testid=stSidebarUserContent]{padding:0 12px 24px!important}
.stApp [data-testid=stSidebarHeader]{height:32px;padding:0 12px}
.stApp [data-testid=stSidebar] [data-testid=stVerticalBlock]{gap:4px}
.stApp [data-testid=stSidebar] .stButton button {border:none;border-radius:11px;padding:6px 12px;
 color:#e6f4ff;min-height:35px;transition:background .2s}
.stApp [data-testid=stSidebar] .stButton button p {color:inherit;font-size:14px}
.stApp [data-testid=stSidebar] .stButton button:hover {background:#ffffff20}
.stApp [data-testid=stSidebar] .stButton button[kind=primary] {background:linear-gradient(105deg,#006788,#0084b0);
 box-shadow:inset 0 0 0 1px #6aedff77,0 4px 14px #00bdff33}
.stApp [data-testid=stSidebar] .stButton button[kind=primary] p {color:white;font-weight:650}
.o-brand {display:flex;align-items:center;gap:11px;color:white;font-size:17px;font-weight:700;margin:0 6px 14px}
.o-brand b{flex-shrink:0}.o-brand b,.o-avatar {background:#9bf2ff;color:#073456;border-radius:13px;display:grid;place-items:center;width:40px;height:40px}
.o-brand small {display:block;color:#c2e5fb;font-size:12px;font-weight:400}
.o-group {font-size:10px;letter-spacing:1.6px;color:#add8ec;padding:14px 12px 4px;text-transform:uppercase;font-weight:700}
.stApp [data-testid=stMainBlockContainer] {max-width:1460px;width:calc(100% - 40px);margin:90px auto 32px;position:relative}
.stApp [data-testid=stMainBlockContainer] {padding:clamp(14px,2vw,30px);background:linear-gradient(125deg,#d8f5ffcf,#c5def5c7 55%,#acf2f2cf);
 border:1px solid #ffffff70;border-radius:26px;box-shadow:0 18px 60px #00183426;min-height:80vh;flex-shrink:0;height:fit-content}
.stApp .st-key-toolbar {position:absolute;top:-73px;left:0;width:100%;background:#081e36a6;border:1px solid #ffffff45;border-radius:40px;padding:6px 12px;align-items:center}
.stApp .st-key-toolbar [data-baseweb=select]>div {background:#eaf8ffed;border:none;border-radius:25px!important;font-size:14px}
.o-account {display:flex;align-items:center;justify-content:flex-end;gap:10px;color:white;font-size:14px}
.o-avatar {border-radius:50%;width:32px;height:32px;font-weight:700;font-size:12px}
.stApp [data-testid=stMain] .stButton button,.stDownloadButton button {border-radius:30px;padding:7px 17px;background:#f4fbffcf}
.stApp [data-testid=stMain] .stButton button[kind=primary] {background:#071c30;color:white;border-color:#071c30}
.stApp [data-testid=stMain] .stButton button:hover {box-shadow:0 3px 9px #083a5a25;border-color:#0085ad}
.stApp .si-hello {font-size:clamp(25px,2.4vw,36px);letter-spacing:-1px;line-height:1.22}
.stApp [data-testid=stCaptionContainer]{color:#294961}
.stApp [data-testid=stMain] :is([data-testid=stMetric],.si-card,[data-testid=stPlotlyChart],details),.o-tile {
 background:linear-gradient(123deg,#f9fdffe8,#ebf7ffb8)!important;border:1px solid #ffffff9c!important;
 border-radius:18px;box-shadow:0 4px 12px #13375d0a}
.stApp [data-testid=stPlotlyChart]{overflow:hidden}
.stApp [data-testid=stExpander]{background:transparent;border:none!important}
.stApp [role=tablist]{border:none;gap:5px!important}
.stApp button[role=tab]{border:none;border-radius:26px;background:#f3faff80;color:#16354b}
.stApp button[role=tab][aria-selected=true]{background:#08213a;color:#fff;border:none}
.o-grid {font-family:system-ui,sans-serif;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px;container-type:inline-size}
.o-tile {padding:18px;transition:transform .2s,box-shadow .2s;min-width:0}
.o-tile strong {font-size:16px;display:block;letter-spacing:-.35px}
.o-tile small,.o-sub {font-size:13px;color:#38566b;display:block}
.o-plot {grid-column:span 3}
.o-mix {grid-column:span 1}
.o-value {font-size:clamp(20px,2.2cqw,32px);font-weight:750;letter-spacing:-.8px;margin-top:11px;overflow-wrap:anywhere}
.o-icon {display:grid;place-items:center;background:white;border-radius:50%;height:32px;width:32px;color:#075579}
.o-bars {display:flex;gap:4%;height:150px;margin:22px 0 26px;background:repeating-linear-gradient(to top,#5381a329 0 1px,transparent 1px 25%)}
.o-bar {flex:1;position:relative;align-self:end;background:linear-gradient(#6ccce7,#99d8ea);border-radius:7px 7px 0 0;text-align:center;min-height:1px}
.o-bar:last-child,.o-bar:hover,.o-bar:focus {background:linear-gradient(#009fd0,#0078b9)}
.o-bar span,.o-bar small {position:absolute;left:50%;transform:translateX(-50%);white-space:nowrap;font-size:12px}
.o-bar span {top:-21px;font-weight:600}
.o-bar small {top:calc(100% + 6px)}
.o-ring {margin:13px auto;border-radius:50%;width:128px;height:128px;display:grid;place-items:center}
.o-ring div {background:#edf8ff;border-radius:50%;width:92px;height:92px;text-align:center;display:grid;align-content:center;font-size:23px;font-weight:750}
.o-row {display:flex;align-items:center;gap:7px;font-size:13px;margin-top:3px}
.o-row i {width:9px;height:9px;border-radius:50%}
.o-row b {margin-left:auto}
@media(min-width:1000px){
 .stApp [data-testid=stSidebar]:is([aria-expanded=true],[data-collapsed=false]) {margin:20px 0 20px 20px;border-radius:22px;min-width:272px!important;max-width:272px!important;height:calc(100vh - 40px)!important}
}
@media(prefers-reduced-motion:no-preference){
 .o-tile:hover {transform:translateY(-3px);box-shadow:0 8px 19px #052b4a1c}
 .o-bar {animation:rise .55s ease-out;transform-origin:bottom}
 @keyframes rise {from{transform:scaleY(.1)}}
 .si-hello {animation:enter .26s ease-out}
 @keyframes enter {from{opacity:0;transform:translateY(6px)}}
}
@media(max-width:1190px){.o-plot,.o-mix {grid-column:span 2}.o-bars{gap:3%}.o-bar span{font-size:10px}}
@media(max-width:990px){.o-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.o-tile{padding:13px}}
@media(max-width:760px){
 .stApp [data-testid=stMainBlockContainer]{margin-top:125px;width:calc(100% - 16px)}
 .stApp [data-testid=stMainBlockContainer]{padding:12px;border-radius:20px}
 div:has(> .st-key-summary_title){min-width:100%!important;flex-basis:100%!important}.o-grid{gap:8px}.o-account{display:none}.st-key-toolbar [data-testid=stColumn]:last-child{display:none}
 .o-bars{height:135px}.o-bar span{font-size:10px}.o-tile small{font-size:12px}
}
[data-testid=stExpandSidebarButton] button {background:#e1f5ff;color:#09243c}
</style>"""


def navigation(st, pages, current, goto):
    icons = ("space_dashboard", "assignment", "person", "health_and_safety", "folder_open",
             "query_stats", "compare_arrows", "work_outline", "description", "monitoring",
             "bookmarks", "settings", "bar_chart", "timeline", "description")
    groups = {0: "Overview", 1: "Investor", 4: "Mutual funds", 7: "Portfolio", 10: "Workspace", 12: "Research & policy"}
    with st.sidebar:
        st.html('<div class="o-brand"><b>SI</b><div>Smart Investor<small>Risk &amp; portfolio</small></div></div>')
        for idx, (page, icon) in enumerate(zip(pages, icons)):
            if idx in groups:
                st.html(f'<div class="o-group">{groups[idx]}</div>')
            st.button(page, key="cta_page_" + page, icon=f":material/{icon}:", width="stretch",
                      on_click=goto, args=(page,), type="primary" if current == page else "secondary")

    def jump():
        if st.session_state.quick_jump:
            goto(st.session_state.quick_jump)
            st.session_state.quick_jump = None

    with st.container(key="toolbar"):
        left, right = st.columns([3, 2], vertical_alignment="center")
        left.selectbox("Search pages", pages, index=None, placeholder="Search pages and tools…",
                       key="quick_jump", on_change=jump, label_visibility="collapsed")
        status = "Example" if st.session_state.get("example_name") else "My workspace"
        right.html(f'<div class="o-account">{status}<span class="o-avatar">SI</span></div>')


def money(n):
    for scale, unit in ((1e7, "Cr"), (1e5, "L"), (1e3, "K")):
        if n >= scale:
            return "₹" + f"{n/scale:.2f}".rstrip("0").rstrip(".") + unit
    return f"₹{n:,.0f}"


def overview(risk, alloc, feas):
    goal = risk.goal
    months = round(goal.horizon_years * 12)
    points = [round(months*i/5) for i in range(6)]
    values = [future_value(goal.current_investments, goal.monthly_contribution,
                           feas.assumed_return, m/12) for m in points]
    peak = max(max(values), 1)
    bars = ""
    for m, value in zip(points, values):
        label = "Now" if not m else f"{m//12}y" if m % 12 == 0 else f"{m}m"
        bars += (f'<div class="o-bar" tabindex="0" title="Month {m} · ₹{value:,.0f}" '
                 f'style="height:{value/peak*92}%"><span>{money(value)}</span><small>{label}</small></div>')
    colours = ("#2475e0", "#08a585", "#f59f28")
    stops, legend, start = [], "", 0
    for (name, weight), colour in zip(alloc.as_dict().items(), colours):
        stops.append(f"{colour} {start:.5%} {start+weight:.5%}")
        start += weight
        legend += f'<div class="o-row"><i style="background:{colour}"></i>{name.title()}<b>{weight:.1%}</b></div>'
    cards = [
        ("M3 6h17v14H3z M3 6l14-4v4 M21 11h-7v4h7z", money(goal.current_investments), "Currently invested"),
        ("M4 7h15l-4-4 M20 17H5l4 4 M19 7l-4 4 M5 17l4-4", money(goal.monthly_contribution), "Monthly SIP"),
        ("M12 3a9 9 0 1 0 9 9 M12 8a4 4 0 1 0 4 4 M12 12L21 3", money(feas.target), "Future goal"),
        ("M4 5h16v16H4z M4 10h16 M8 3v4 M16 3v4", f"{goal.horizon_years:g} yr", "Time horizon"),
        ("M12 2l8 4v6q0 6-8 10-8-4-8-10V6z M8 12l3 3 5-6", f"{risk.tolerance:.0f}/100", "Risk tolerance"),
        ("M4 20v-6h3v6z M11 20V9h3v11z M18 20V4h3v16z", f"{risk.capacity:.0f}/100", "Risk capacity"),
        ("M3 18l6-7 4 4 8-10 M14 5h7v7", f"{risk.required:.0f}/100", "Required risk"),
        ("M4 20V4 M4 5q4-3 8 0t8 0v10q-4 3-8 0t-8 0", money(feas.shortfall), "Projected shortfall"),
    ]
    tiles = "".join(f'<div class="o-tile"><div class="o-icon"><svg width="18" height="18" viewBox="0 0 24 24" '
                    f'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round">'
                    f'<path d="{path}"/></svg></div><div class="o-value">{value}</div><small>{label}</small></div>'
                    for path, value, label in cards)
    return f"""<div class="o-grid"><div class="o-tile o-plot"><strong>Projected portfolio value</strong>
    <small>Illustration at {feas.assumed_return:.2%} a year · Includes monthly SIP</small>
    <div class="o-bars">{bars}</div></div>
    <div class="o-tile o-mix"><strong>Model allocation</strong>
    <div class="o-ring" style="background:conic-gradient({','.join(stops)})">
    <div>{risk.overall:.0f}<small>Risk / 100</small></div></div>{legend}</div>{tiles}</div>"""


def dashboard(st, risk, alloc, feas, suit, goto):
    preview = risk is None
    if preview:
        name = next(k for k in BRIEF_EXAMPLES if k.startswith("Priya"))
        answers = BRIEF_EXAMPLES[name]
        risk = assess(InvestorInputs(dict(answers), brief=True))
        alloc = allocation_for(risk.profile, risk.liquidity_horizon)
        feas = assess_goal(risk, alloc, DEFAULT_ASSUMPTIONS, answers["shortfall_preference"])
    with st.container(horizontal=True, vertical_alignment="center"):
        with st.container(width="stretch", key="summary_title"):
            prefix = "Fictional preview · " + name + " · " if preview else ""
            label = prefix + risk.profile + (" · provisional" if risk.provisional else "")
            st.html(f'<h1 class="si-hello">Investor overview</h1><div class="o-sub">{escape(label)}</div>')
        if preview:
            st.button("Browse funds", on_click=goto, args=("Fund Directory",), key="cta_directory")
            st.button("Resume assessment" if st.session_state.get("wiz_step") else "Start assessment",
                      type="primary", on_click=goto, args=("Risk Assessment", None, "wizard"), key="cta_start")
        else:
            st.button("View report", on_click=goto, args=("Reports",), key="cta_report")
            st.button("Review my profile", on_click=goto, args=("Risk Profile",), type="primary")
    from .review import overview_panel
    overview_panel(st, risk, alloc, feas)
    with st.expander("Projection, risk scores and assumptions"):
        st.markdown(overview(risk, alloc, feas).replace("\n", ""), unsafe_allow_html=True)
    if not preview:
        st.markdown(f"**{suit.status}** · {suit.headline}")
        st.caption(f"Next review · {risk.next_review:%d %b %Y}")
    st.caption("For planning only. Actual returns may vary and losses are possible.")
