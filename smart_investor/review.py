"""Investor workspace views. All analytics use the selected series or assessment."""
from datetime import date
from html import escape

import pandas as pd
import plotly.graph_objects as go

from . import category_metrics, dry_periods, fund_analytics as fa, scheme_catalog
from .allocation import equity_cap_for_horizon, EQUITY_BANDS, MIN_CASH
from .sector_analysis import SECTOR_PROXY_SEARCH


def navigation(st, page, goto):
    st.html("""<style>
    .stApp .st-key-reviewnav {background:#102d48;border-radius:16px;padding:10px 14px;align-items:center}
    .stApp .st-key-reviewnav button {background:#183e5d!important;border:none;color:#eef8ff!important;padding:6px 12px}
    .stApp .st-key-reviewnav button p {color:inherit!important}
    .stApp .st-key-reviewnav button:is(:hover,[kind=primary]) {background:#225071!important;color:#79f1dd!important}
    @media(max-width:640px){.stApp .st-key-reviewnav{gap:5px!important;padding:10px}.stApp .st-key-reviewnav button{padding:5px 8px!important}.stApp .st-key-reviewnav button p{font-size:13px!important}}
    </style>""")
    with st.container(horizontal=True, key="reviewnav"):
        st.html('<b style="color:white;font-size:19px">◢ Smart Investor</b>', width="content")
        for label, target in [("Overview", "Dashboard"), ("Funds", "Fund Directory"),
                              ("Sectors", "Sectors"), ("Cycles", "Cycles"),
                              ("IPS", "Investment Policy Statement")]:
            active = page == target or (label == "Funds" and page in ("MF Research", "Fund Comparison"))
            st.button(label, key="cta_review_" + label, on_click=goto, args=(target,),
                      type="primary" if active else "secondary")


def banner(st, label, title, detail):
    st.html(f"""<div style="padding:24px 28px;background:linear-gradient(115deg,#113459,#105679 62%,#097e80);
        color:#c3f0f0;border-radius:20px;overflow-wrap:anywhere">
        <b style="letter-spacing:1.5px;font-size:13px">{escape(label.upper())}</b>
        <div style="font-size:clamp(23px,3vw,36px);font-weight:bold;color:white">{escape(title)}</div>
        {escape(detail)}</div>""")


def overview_panel(st, risk, alloc, feas):
    g = risk.goal
    banner(st, "Future goal", f"₹{feas.target:,.0f}",
           f"Invested ₹{g.current_investments:,.0f}  ·  SIP ₹{g.monthly_contribution:,.0f}/month  ·  "
           f"{g.horizon_years:g} years  ·  Projected gap ₹{feas.shortfall:,.0f}")
    left, right = st.columns(2)
    weights = alloc.as_dict()
    with left.container(border=True):
        st.subheader("Target allocation")
        fig = go.Figure(go.Pie(labels=list(weights), values=list(weights.values()), hole=.68,
                              sort=False, marker_colors=["#226dda", "#12aca0", "#efb558"]))
        fig.update_layout(height=195, margin=dict(t=8, b=8, l=8, r=8))
        st.plotly_chart(fig, width="stretch")
    with right.container(border=True):
        st.subheader("Monthly allocation")
        for asset, w in weights.items():
            st.write(f"**{asset.title()}** · {w:.1%} · ₹{g.monthly_contribution*w:,.0f}")
        st.caption(f"Illustrative growth assumption {feas.assumed_return:.2%} per year")


def annual(nav, as_of):
    """Use adjacent December closes only. Never bridge missing years."""
    s = fa.clean_nav(nav)
    closes = s[s.index.month == 12]
    closes = closes.groupby(closes.index.year).last()
    years = range(as_of.year - 21, as_of.year)
    return closes.reindex(years).pct_change(fill_method=None).iloc[1:].rename("Return")


def trailing(nav, years):
    s = fa.clean_nav(nav)
    if s.empty:
        return float("nan")
    start = s.index[-1] - pd.DateOffset(years=years)
    prior = s.loc[:start]
    if prior.empty or (start - prior.index[-1]).days > 7:
        return float("nan")
    return fa.cagr(s.loc[prior.index[-1]:])


def display(x, spec=".1%"):
    return format(x, spec) if pd.notna(x) else "—"


def episodes(st, s):
    depth = st.slider("Minimum peak-to-trough loss (%)", 0, 50, 10, key="review_depth")
    ep = dry_periods.drawdown_episodes(s, depth / 100)
    if ep.empty:
        st.info("No qualifying decline in the observed history.")
        return
    done = ep[~ep.ongoing].underwater_days
    avg = f"{done.mean():,.0f} days" if len(done) else "—"
    st.write(f"**Average peak to recovery** · {avg} across {len(done)} completed periods")
    st.caption("A dry period ends when the previous peak is regained. Open periods run through the last observation.")
    st.dataframe(pd.DataFrame({"Peak": ep.peak_date.dt.date, "Low": ep.trough_date.dt.date,
                               "Recovered": ep.recovery_date.dt.strftime("%d %b %Y").fillna("Open"),
                               "Worst loss": ep.depth.map(display), "Days below peak": ep.underwater_days}),
                 hide_index=True, width="stretch")


def scheme(st, navs, bench, meta, note):
    name = st.selectbox("Scheme analysis", list(navs), key="review_scheme")
    s = fa.clean_nav(navs[name])
    m = meta.get(name, {})
    if len(s) < 2:
        st.warning("Insufficient NAV history.")
        return
    label = m.get("fund_house") or "Uploaded series · identity unverified"
    options = " · ".join([scheme_catalog.parse_plan(name), scheme_catalog.parse_option(name)]) if m else ""
    banner(st, label, name, f"{options} · {s.index[0]:%d %b %Y} to {s.index[-1]:%d %b %Y} · {note}")
    st.caption("Plan and option inferred from name. Check against AMC records. Cash distributions are excluded.")
    shared = s.index.intersection(bench.index) if bench is not None else s.index
    rows = []
    for y in (1, 3, 5):
        x = trailing(s.loc[shared], y)
        b = trailing(bench.loc[shared], y) if bench is not None else float("nan")
        rows.append([f"{y}Y", display(x), display(b), display((x-b)*100, "+.2f")])
    st.subheader("Annualised returns")
    st.table(pd.DataFrame(rows, columns=["Period", "Scheme", "Benchmark", "Gap (pp)"]).set_index("Period"))
    st.caption(f"Common end date {shared.max():%d %b %Y}" if len(shared) else "No shared NAV dates.")
    st.caption("A dash means missing history or benchmark. Gap is in percentage points.")
    with st.container(border=True):
        st.write("**Full-history risk** · daily NAVs assumed")
        ratios = [("Sharpe", fa.sharpe(s)), ("Sortino", category_metrics.sortino(s)),
                  ("Beta", fa.beta(s, bench) if bench is not None else None)]
        for col, (title, val) in zip(st.columns(3), ratios):
            col.metric(title, display(val, ".2f"))
        st.write(f"Max drawdown **{fa.max_drawdown(s):.1%}** · Expense ratio **{display(m.get('expense_ratio'), '.2%')}**")
        st.caption(f"Annual risk-free assumption {fa.DEFAULT_RF:.1%}. Expense ratio is a user input.")
    with st.expander("Drawdowns and recovery"):
        episodes(st, s)


def fundamentals(st, name, s, risk, suit, demo):
    from .sector_strategy import eligible

    st.subheader("Fundamentals and allocation review")
    st.caption("Enter verified sector-level figures and historical medians from the same source. "
               "Use percentage points for rates. These figures are not included in NAV feeds.")
    sector = st.radio("Ratio set", ["Companies", "Banks"], horizontal=True, key="ratio_" + name)
    metrics = (["P/B", "ROE %", "Net interest margin %", "Gross NPA %"] if sector == "Banks"
               else ["P/E", "P/B", "ROE %", "EPS growth %", "Debt / equity", "Operating margin %"])
    key = name + sector
    with st.expander("Enter fundamentals and source"):
        source = st.text_input("Factsheet / index source", key="src_" + key)
        asof = st.date_input("Observation date", value=None, max_value=date.today(), key="date_" + key)
        frame = pd.DataFrame({"Ratio": metrics, "Current": float("nan"), "10Y median": float("nan")})
        data = st.data_editor(frame, disabled=["Ratio"], hide_index=True, key="edit_ratios_" + key)
    if data.Current.notna().any():
        st.table(data.set_index("Ratio"))
    if demo:
        st.info("Demo only. No allocation decision.")
    elif not risk:
        st.info("Complete the risk assessment before checking sector suitability.")
    elif not eligible(risk) or risk.provisional or suit.status != "Consistent":
        st.warning(f"No new sector allocation · {risk.profile} · {suit.status}. "
                   "Review tolerance, goal funding and investment horizon first.")
    elif not source.strip() or not asof or data.isna().any().any():
        st.info("Decision pending · source, date and complete ratios required.")
    elif not 0 <= (date.today() - s.index[-1].date()).days <= 10 or (date.today()-asof).days > 120:
        st.warning("Decision pending · check NAV and fundamentals dates.")
    elif annual(s, date.today()).tail(5).isna().any():
        st.info("Decision pending · five consecutive complete annual returns required.")
    else:
        cheap = {"P/E", "P/B", "Debt / equity", "Gross NPA %"}
        concerns = []
        for ratio, now, median in data.itertuples(index=False, name=None):
            if ratio in {"P/E", "P/B"} and min(now, median) <= 0:
                st.warning("Decision pending · non-positive valuation multiples need manual review.")
                return
            if (now > median if ratio in cheap else now < median):
                concerns.append(ratio)
        if concerns:
            st.warning("Watchlist · less favourable than the supplied medians on " + ", ".join(concerns))
        else:
            st.info("Eligible for further review · check drawdowns, portfolio overlap and exposure limits before allocation.")
    st.caption("Illustrative screen only. Lower valuation, leverage and bad loans and higher profitability "
               "or growth are favoured. Source and comparability require independent verification.")


def sectors(st, page, pick_data, risk, suit, goto):
    from .data_loader import sample_sectors

    st.title("Sector comparison" if page == "Sectors" else "Sector cycles")
    st.caption("Use a sector index or Growth proxy for each sector. Fund costs, holdings and tracking "
               "differences affect results. NAV changes exclude distributions.")
    mode = st.radio("Research source", ["Live / CSV", "Fictional demo"], horizontal=True, key="cycle_mode")
    demo = mode == "Fictional demo"
    if demo:
        navs, _, _ = sample_sectors()
        st.warning("Synthetic histories for exploration only.")
    else:
        with st.expander("Select sector proxies or upload histories", expanded=not st.session_state.get("cycle_pick")):
            st.caption("Suggested searches · " + " · ".join(SECTOR_PROXY_SEARCH))
            navs, _, _, note = pick_data("cycle", "sector")
            st.caption(note)
    valid = {}
    for name, nav in navs.items():
        s = fa.clean_nav(nav)
        if len(s) >= 2 and s.index[-1].date() <= date.today():
            valid[name] = s
        else:
            st.warning(f"Check dates and prices for {name}.")
    if not valid:
        st.info("Select one or more series to begin. For 20 annual returns, include 21 consecutive December closes.")
        return
    today = date.today()
    if page == "Sectors":
        rows = []
        for name, s in valid.items():
            r = annual(s, today)
            rows.append({"Sector / proxy": name, "Latest NAV date": s.index[-1].date(),
                         str(today.year-1): display(r.iloc[-1]), "Years covered": f"{r.count()}/20",
                         "Positive years": int((r > 0).sum()), "Full CAGR": display(fa.cagr(s)),
                         "Max fall": display(fa.max_drawdown(s)), "Below peak": display(s.iloc[-1]/s.max()-1)})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("Full CAGR and drawdowns use each series’ own history. Select a proxy to inspect the dates.")
        st.selectbox("Sector / proxy", list(valid), key="cycle_name")
        st.button("Explore cycles →", on_click=goto, args=("Cycles",), key="cta_cycles", type="primary")
        return
    name = st.selectbox("Sector / proxy", list(valid), key="cycle_name")
    s = valid[name]
    r = annual(s, today)
    banner(st, "Annual returns", f"{r.count()} of 20 years available",
           f"{(r > 0).sum()} positive · {(r < 0).sum()} negative · NAV history {s.index[0]:%d %b %Y} to {s.index[-1]:%d %b %Y}")
    fig = go.Figure(go.Bar(x=r.index, y=r, marker_color=["#0b9f8d" if x >= 0 else "#de706a" for x in r],
                           hovertemplate="%{x} · %{y:.2%}<extra></extra>"))
    fig.update_layout(height=300, yaxis_tickformat=".0%", xaxis_dtick=1, xaxis_tickangle=-50,
                      xaxis_range=[today.year-20.5, today.year-.5], margin=dict(l=10,r=10,t=12,b=12))
    st.plotly_chart(fig, width="stretch")
    st.caption("Last available December NAV to next December NAV. Missing years stay blank.")
    with st.expander("Annual profit and loss in rupees"):
        amount = st.number_input("Starting investment (INR)", min_value=1, value=100000)
        # Each uninterrupted span has its own cost basis.
        growth = (1+r).groupby(r.isna().cumsum()).cumprod()
        opening = (growth/(1+r))*amount
        table = pd.DataFrame({"Return %": r*100, "Opening INR": opening, "Gain / loss INR": opening*r,
                              "Closing INR": growth*amount})
        table.index.name = "Year"
        st.caption("The starting investment resets after each data gap. No contributions or tax.")
        st.dataframe(table.round(2), width="stretch")
        st.download_button("Download annual data", table.to_csv(), "sector_returns.csv", key="dl_cycles")
    with st.container(border=True):
        st.subheader("Dry periods · full history")
        episodes(st, s)
    fundamentals(st, name, s, risk, suit, demo)


def policy_text(st, risk, alloc, feas, suit, purposes, triggers, disclaimer):
    goal = risk.goal
    low, high = EQUITY_BANDS[risk.profile]
    cap = min(high, equity_cap_for_horizon(risk.liquidity_horizon))
    ref = st.session_state.get("example_name") or st.session_state.get("investor_ref") or "Current assessment"
    ref = " ".join(str(ref).split())
    example = "Fictional example · " if st.session_state.get("example_name") else ""
    objective = ", ".join(purposes or []) or "Fund the stated financial goal"
    actions = "\n".join("- " + item for item in [*suit.actions, *triggers])
    return f"""# Investment Policy Statement
Draft for review · {example}{ref} · {date.today():%d %b %Y}

## 01  Objective and cash flows
{objective}

Fund INR {feas.target:,.0f} in {goal.horizon_years:g} years with INR {goal.current_investments:,.0f} invested and INR {goal.monthly_contribution:,.0f} contributed monthly.
Inflation adjustment: {format(goal.inflation_rate, '.1%') if goal.inflation_linked else 'fixed target'}. Illustrative return {feas.assumed_return:.2%} a year. Base projection INR {feas.base_value:,.0f}. Projected shortfall INR {feas.shortfall:,.0f}.

## 02  Risk and constraints
{risk.profile} · Capacity {risk.capacity:.0f}/100 ({risk.capacity_level}) · Tolerance {risk.tolerance:.0f}/100 ({risk.tolerance_level}) · Liquidity horizon {risk.liquidity_horizon:g} years.

**{suit.status}** · {suit.headline}

Confirm emergency reserves, withdrawal dates, tax status, legal restrictions and personal exclusions before approval.

## 03  Strategic allocation
| Asset | Target | Monthly INR |
| --- | --- | --- |
| Equity | {alloc.equity:.1%} | {alloc.equity*goal.monthly_contribution:,.0f} |
| Debt | {alloc.debt:.1%} | {alloc.debt*goal.monthly_contribution:,.0f} |
| Cash | {alloc.cash:.1%} | {alloc.cash*goal.monthly_contribution:,.0f} |

Equity range {min(low, cap):.1%} to {cap:.1%}. Maintain at least {MIN_CASH[risk.profile]:.1%} cash. Debt fills the balance.

## 04  Implementation and monitoring
- Proposed holdings: diversified equity, high-quality debt and cash. Dedicated sector exposure and leverage require separate approval.
- Agree equity, debt and cash benchmark indices before funding. Compare annually using the target weights above.
- Check drift quarterly and use contributions first. Review costs, taxes and liquidity before switching.
- Reassess after changes to income, goals or loss capacity. Next scheduled review {risk.next_review:%d %b %Y}.

{actions}

Investor signature __________________    Adviser __________________    Date __________

{disclaimer}"""


def policy(st, text, pdf_available):
    with st.container(border=True):
        st.markdown(text)
    st.download_button("Download IPS", text, "investment_policy.md", key="dl_ips")
    if pdf_available:
        from .pdf_report import markdown_to_pdf
        st.download_button("Save IPS as PDF", markdown_to_pdf(text, title="Investment Policy Statement"),
                           "investment_policy.pdf", "application/pdf", key="dl_policy_pdf")
