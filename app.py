"""Smart Investor Risk Profile - Streamlit app (fund directory and five-step assessment).

Run:  streamlit run app.py
"""
import html
from importlib.util import find_spec
import json
import os
from datetime import date, datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from smart_investor import allocation as alloc_mod
from smart_investor import category_metrics as cmx
from smart_investor import crash as crash_mod
from smart_investor import data_quality as dq
from smart_investor import dry_periods as dp
from smart_investor import data_loader as dl
from smart_investor import strategy, sector_strategy
from smart_investor import finance
from smart_investor import focused_portfolio as fp_mod
from smart_investor import fund_analytics as fa
from smart_investor import fund_scoring as fsc
from smart_investor import monitoring as mon
from smart_investor import overlap as ovl
from smart_investor import persistence
from smart_investor import portfolio_builder as pb
from smart_investor import scheme_catalog as sch
from smart_investor import scorecard as sc
from smart_investor import sector_analysis as sa
from smart_investor import technicals as tech
from smart_investor import theme, ocean
from smart_investor.config import DISCLOSURES, LIMITATIONS, METHODOLOGY_VERSION, PRODUCT_NAME, REVIEW_TRIGGER_TEXT
from smart_investor.export import build_bundle
from smart_investor.funds_catalog import CATEGORIES, VERIFY_NOTE, hybrid_alternatives, profile_matrix, shortlist
from smart_investor.goal import assess_goal
PDF_AVAILABLE = find_spec("reportlab") is not None
if PDF_AVAILABLE:
    from smart_investor.pdf_report import markdown_to_pdf
from smart_investor.questionnaire import (QUESTIONNAIRE_VERSION, TOLERABLE_DECLINE, InvestorInputs,
                                          ValidationError, missing_questions)
from smart_investor.report import (DISCLAIMER, build_report, eligibility_section, monitoring_section, portfolio_section,
                                   scorecard_section, sector_section)
from smart_investor.risk_engine import PROFILES, assess
from smart_investor.brief import QUESTIONS as ALL_QUESTIONS, SECTIONS
from smart_investor.directory import directory
from smart_investor.samples import BRIEF_EXAMPLES
from smart_investor.suitability import assess_suitability

st.set_page_config(page_title="Smart Investor Risk Profile", page_icon=":material/account_balance:", layout="wide")

_BUTTON_KEYS = ("FormSubmitter", "cta_", "res_", "dl_", "need_", "ov_tpl", "del_btn", "del_all", "save_all", "rep_pdf", "rep_md", "edit_sec_")
# Keep every widget value when its page or wizard step is not on screen (Streamlit drops unrendered widget state otherwise).
for _k in list(st.session_state.keys()):
    if _k.startswith("meeting_") or "edit" in _k or _k.endswith("_up") or _k.startswith(_BUTTON_KEYS):
        continue
    try:
        st.session_state[_k] = st.session_state[_k]
    except Exception:
        pass

theme.apply(st, st.session_state.get("palette") or None)
if "session_id" not in st.session_state:
    st.session_state["session_id"] = persistence.new_session_id()

PAGE_LIST = ["Dashboard", "Risk Assessment", "Risk Profile", "Financial Health", "Fund Directory", "MF Research", "Fund Comparison",
             "Portfolio Builder", "Reports", "Monitoring", "Saved & Profiles", "Guide & Settings"]
P_DASH, P_ASMT, P_PROFILE, P_FIN, P_DIRECTORY, P_RESEARCH, P_CMP, P_PORT, P_REPORT, P_MON, P_PROFILES, P_GUIDE = PAGE_LIST
if st.session_state.get("nav") not in PAGE_LIST:
    # Preserve the current screen when upgrading from emoji-prefixed labels.
    previous = st.session_state.get("nav", "").split("  ", 1)[-1]
    st.session_state["nav"] = previous if previous in PAGE_LIST else P_DASH


def goto(page: str, step: int | None = None, view: str | None = None):
    """Button callback: switch page (and optionally the wizard step/view)."""
    st.session_state["nav"] = page
    if step is not None:
        st.session_state["wiz_step"] = step
    if view is not None:
        st.session_state["asmt_view"] = view


PAGE = st.session_state["nav"]
NAV_GROUPS = {
    "Dashboard": (P_DASH,),
    "My profile": (P_ASMT, P_PROFILE, P_FIN),
    "Funds": (P_DIRECTORY, P_RESEARCH, P_CMP),
    "Portfolio": (P_PORT, P_MON),
    "Reports & records": (P_REPORT, P_PROFILES),
    "Guide & Settings": (P_GUIDE,),
}
if theme.NAME == "glass":
    ocean.navigation(st, PAGE_LIST, PAGE, goto)
else:
    with st.sidebar:
        st.markdown(theme.brand_html(), unsafe_allow_html=True)
        for section, pages in NAV_GROUPS.items():
            active = PAGE in pages
            destination = P_PROFILE if section == "My profile" and st.session_state.get("calculated") else pages[0]
            st.button(section, key="cta_group_" + pages[0], width="stretch",
                      on_click=goto, args=(destination,), type="primary" if active else "secondary")
            if active and len(pages) > 1:
                with st.container(key="subnav", gap="small"):
                    for page in pages:
                        st.button(page, key="cta_page_" + page, width="stretch",
                                  type="primary" if PAGE == page else "secondary", on_click=goto, args=(page,))

QKEY = "q_{}".format


# ------------------------------------------------------------------ reusable data-source picker
QKEY = "q_{}".format


# ------------------------------------------------------------------ reusable data-source picker
@st.cache_data(ttl=3600, show_spinner="Loading the full scheme list from mfapi.in (first time only, can take a minute)...")
def _cached_catalog():
    try:
        return sch.load_catalog(dl.CACHE_DIR / "schemes.json", max_age_days=1)
    except Exception:
        return None


def get_catalog():
    try:
        return _cached_catalog()
    except Exception:
        return None

def pick_data(prefix: str, kind: str):
    """Data-source UI shared by the fund and sector tabs. kind = 'fund' or 'sector'. Returns navs, bench, meta, note."""
    label = "sector proxies (sector index funds / ETFs)" if kind == "sector" else "funds"
    source = st.radio("Data source", ["Live from mfapi.in", "Upload CSVs (date, nav)"],
                      horizontal=True, key=f"{prefix}_src")
    navs, bench, meta, note = {}, None, {}, ""
    if source.startswith("Live"):
        hint = ("Search a sector proxy, e.g. 'nifty bank index direct growth'" if kind == "sector"
                else "Search scheme name (e.g. 'nifty 50 index direct growth')")
        store = st.session_state.setdefault(f"{prefix}_store", {})   # label -> scheme code, kept across filter changes
        cat = get_catalog()
        opts = {}
        if cat is not None:
            f_text = st.text_input("Search scheme names", placeholder="Try small cap", key=f"{prefix}_text")
            with st.expander("Filter by fund house, category, sector or plan"):
                st.caption("Filters use scheme names. Confirm categories against the AMFI information.")
                r1, r2, r3 = st.columns(3)
                f_amc = r1.selectbox("AMC (fund house)", [sch.ALL] + sorted(cat["amc"].unique()), key=f"{prefix}_amc")
                f_cat = r2.selectbox("Category", [sch.ALL] + sorted(cat["category"].unique()), key=f"{prefix}_cat")
                f_sec = r3.selectbox("Sector / theme", [sch.ALL] + sorted(cat["sector"].unique()), key=f"{prefix}_sec_f")
                r4, r5 = st.columns(2)
                f_plan = r4.radio("Plan", ["Both", "Direct", "Regular"], horizontal=True, key=f"{prefix}_plan")
                f_growth = r5.checkbox("Growth option only", value=False, key=f"{prefix}_growth",
                                       help="IDCW/bonus NAVs drop when money is paid out, which distorts return and drawdown figures.")
            res = sch.filter_catalog(cat, f_amc, f_cat, f_sec, f_plan, f_growth, f_text)
            shown = res
            st.caption(f"{len(res):,} matching scheme codes. NAV changes do not include distributions. Compare like options.")
            opts = {f"{r.name} ({r.code})": r.code for r in shown.itertuples()}
        else:
            st.warning("Could not load the full scheme list from mfapi.in, so filters are unavailable. Search by name instead.")
            q = st.text_input(hint, key=f"{prefix}_q")
            if q:
                try:
                    opts = {f"{f['schemeName']} ({f['schemeCode']})": f["schemeCode"] for f in dl.search_schemes(q)}
                except Exception as e:
                    st.error(f"Search failed ({e}). Upload historical NAV CSVs instead.")
        all_opts = {**opts, **store}                      # earlier picks stay selectable whatever the filters
        chosen = st.multiselect(f"Selected {label} (add from the matches above; picks are kept)", list(all_opts), key=f"{prefix}_pick")
        st.session_state[f"{prefix}_store"] = {lab: all_opts[lab] for lab in chosen}
        if all_opts:
            try:
                bq = st.text_input("Benchmark scheme (optional, e.g. a Nifty 50 index fund)", key=f"{prefix}_bq")
                for lab in chosen:
                    try:
                        series, m = dl.fetch_nav(all_opts[lab])
                    except Exception as exc:
                        st.warning(f"{lab}: history unavailable ({exc}).")
                        continue
                    name = f"{m['name']} ({all_opts[lab]})"
                    navs[name] = series
                    meta[name] = m
                    note = "mfapi.in (AMFI NAV history, cache up to 6 hours)"
                if navs:
                    st.dataframe(pd.DataFrame([{"Scheme": n, "Fund house": meta[n]["fund_house"],
                        "Category": meta[n]["category"], "Latest NAV (INR)": float(series.iloc[-1]),
                        "NAV date": series.index[-1].date(), "Source": meta[n]["source"]}
                        for n, series in navs.items()]), width="stretch", hide_index=True)
                if bq:
                    bf = dl.search_schemes(bq)[:10]
                    if bf:
                        bl = st.selectbox("Benchmark match", [f"{f['schemeName']} ({f['schemeCode']})" for f in bf], key=f"{prefix}_bm")
                        bench, _ = dl.fetch_nav(bl.rsplit("(", 1)[1].rstrip(")"))
                if kind == "fund":
                    st.caption("Expense ratio and holdings concentration are not in NAV data; enter them below.")
                    for n in navs:
                        c1, c2 = st.columns(2)
                        meta[n]["expense_ratio"] = c1.number_input(f"{n[:40]} expense ratio %", 0.0, 5.0, 0.0, 0.05, key=f"{prefix}_er_{n}") / 100 or float("nan")
                        meta[n]["top10_concentration"] = c2.number_input(f"{n[:40]} top-10 holdings %", 0.0, 100.0, 0.0, 1.0, key=f"{prefix}_tc_{n}") / 100 or float("nan")
            except Exception as e:  # network / API errors
                st.error(f"Could not reach mfapi.in ({e}). Upload historical NAV CSVs instead.")
    else:
        files = st.file_uploader("NAV / price CSVs, one per series (columns: date, nav)", type="csv", accept_multiple_files=True, key=f"{prefix}_up")
        for f in files or []:
            try:
                nm = f.name.rsplit(".", 1)[0]
                navs[nm] = dl.load_csv_nav(f)
                meta[nm] = {}
            except ValueError as e:
                st.error(f"{f.name}: {e}")
        bf = st.file_uploader("Benchmark CSV (optional)", type="csv", key=f"{prefix}_ubf")
        if bf:
            try:
                bench = dl.load_csv_nav(bf)
            except ValueError as exc:
                st.error(str(exc))
        if navs:
            note = "User-uploaded NAV files."
    return navs, bench, meta, note


# ------------------------------------------------------------------ questionnaire: state, wizard, draft
TOTAL_STEPS = len(SECTIONS)
STEP_ICON = {i: f"{i:02d}" for i in SECTIONS}


def assessment_keys():
    fields = {"investor_ref", "calculated", "wiz_flag", "wiz_step", "asmt_view", "draft_saved_at",
              "fund_table", "data_note", "data_as_of", "score_context"}
    fields.update(QKEY(q.key) for q in ALL_QUESTIONS)
    fields.update(k for k in st.session_state if k.startswith(("extra_sections", "extra_files", "export_")))
    return fields


def load_example(name):
    state = st.session_state
    keys = assessment_keys()
    if "original_assessment" not in state:
        state["original_assessment"] = {k: state[k] for k in keys if k in state}
    for k in keys:
        state.pop(k, None)
    state.pop("consent_ok", None)
    answers = BRIEF_EXAMPLES[name]
    for q in ALL_QUESTIONS:
        value = answers[q.key]
        state[QKEY(q.key)] = list(value) if q.kind == "multi" else value
    state["example_name"] = name
    state["investor_ref"] = "Example · " + name
    state["wiz_step"] = 1
    _calculate()


def restore_assessment():
    state = st.session_state
    for k in assessment_keys():
        state.pop(k, None)
    state.pop("example_name", None)
    state.pop("consent_ok", None)
    state.update(state.pop("original_assessment", {}))
    goto(P_ASMT)


def example_picker():
    with st.expander("Try a prefilled risk profile"):
        st.caption("Choose a fictional investor to see the result. You can edit all 25 answers or return to your own draft.")
        name = st.selectbox("Example investor", list(BRIEF_EXAMPLES), key="example_choice")
        values = BRIEF_EXAMPLES[name]
        st.caption(f"Goal ₹{values['goal_amount']:,.0f} · {values['goal_years']:g} years · "
                   f"Invested ₹{values['invested']:,.0f} · Monthly SIP ₹{values['monthly_contribution']:,.0f}")
        st.button("Load example and view profile", key="cta_load_example", on_click=load_example, args=(name,))


def clear_answers():
    for q in ALL_QUESTIONS:
        st.session_state.pop(QKEY(q.key), None)
    for k in ("calculated", "wiz_flag"):
        st.session_state.pop(k, None)
    st.session_state.pop("investor_ref", None)
    st.session_state["wiz_step"] = 1
    st.session_state["asmt_view"] = "wizard"


def collect_inputs() -> InvestorInputs:
    ans = {}
    for q in ALL_QUESTIONS:
        v = st.session_state.get(QKEY(q.key))
        ans[q.key] = list(v or []) if q.kind == "multi" else (v if v is not None or q.kind != "text" else "")
    return InvestorInputs(ans, brief=True)


def render_question(q):
    label = f"{q.display_num}. {q.text} *" if q.required else q.text
    key = QKEY(q.key)
    if q.kind == "single":
        opts = list(q.options)
        if len(opts) > 4 or sum(map(len, opts)) > 100:
            st.selectbox(label, opts, index=None, placeholder="Choose an answer", key=key, help=q.help or None)
        else:
            st.radio(label, opts, index=None, key=key, horizontal=True, help=q.help or None)
    elif q.kind == "multi":
        st.multiselect(label, list(q.options), key=key, placeholder="Select all that apply")
    elif q.kind == "number":
        if q.key == "goal_years":
            st.number_input(label, min_value=0.5, max_value=50.0, value=None, step=0.5, format="%.1f", key=key, placeholder="years")
        else:
            st.number_input(label, min_value=0.0, value=None, step=1000.0, format="%.0f", key=key, placeholder="₹ amount")
    else:
        st.text_area(label, key=key, height=70)


def step_missing(sec: int):
    return [q for q in missing_questions(collect_inputs()) if q.section == sec]


def _continue():
    step = st.session_state.get("wiz_step", 1)
    miss = step_missing(step)
    if miss:
        st.session_state["wiz_flag"] = {q.key for q in miss}
    else:
        st.session_state["wiz_flag"] = set()
        st.session_state["wiz_step"] = min(step + 1, TOTAL_STEPS)


def _back():
    st.session_state["wiz_step"] = max(st.session_state.get("wiz_step", 1) - 1, 1)


def _save_draft():
    st.session_state["draft_saved_at"] = datetime.now().strftime("%H:%M:%S")
    st.session_state["_toast_draft"] = True


def _calculate():
    st.session_state["review_revision"] = st.session_state.get("review_revision", 0) + 1
    st.session_state["calculated"] = True
    st.session_state["asmt_view"] = "results"
    st.session_state["nav"] = P_PROFILE



def persistence_log(event: str, detail: str = ""):
    try:
        conn = persistence.connect()
        persistence.log_event(conn, st.session_state["session_id"], event, detail)
        conn.close()
    except Exception:
        pass


def draft_json() -> str:
    d = {QKEY(q.key): st.session_state.get(QKEY(q.key)) for q in ALL_QUESTIONS}
    d["_form"] = "brief-25"
    d["_example"] = st.session_state.get("example_name")
    d["investor_ref"] = st.session_state.get("investor_ref", "")
    d["_methodology_version"] = METHODOLOGY_VERSION
    return json.dumps(d, default=str)


def apply_uploaded_draft():
    up = st.session_state.get("draft_up")
    if up is None:
        return
    try:
        d = json.loads(up.getvalue().decode("utf-8"))
        if not isinstance(d, dict) or not any(QKEY(q.key) in d for q in ALL_QUESTIONS):
            raise ValueError("No recognised answers")
        restored = {}
        for q in ALL_QUESTIONS:
            v = d.get(QKEY(q.key))
            if v is None:
                continue
            if ((q.kind == "single" and v not in q.options) or
                (q.kind == "multi" and (not isinstance(v, list) or any(x not in q.options for x in v))) or
                (q.kind == "number" and (type(v) not in (int,float) or not 0 <= v < float("inf") or
                 (q.key == "goal_years" and not 0.5 <= v <= 50)))):
                raise ValueError(f"Invalid answer for {q.label}")
            restored[QKEY(q.key)] = float(v) if q.kind == "number" else v
        demo = d.get("_example")
        if isinstance(demo, str) and demo in BRIEF_EXAMPLES:
            load_example(demo)
            goto(P_ASMT)
        elif "example_name" in st.session_state:
            raise ValueError("Return to your own answers before restoring a personal draft.")
        clear_answers()
        st.session_state.update(restored)
        st.session_state["investor_ref"] = str(d.get("investor_ref", ""))
        st.session_state["_toast_restored"] = True
    except Exception as e:
        st.error(f"Could not read that draft file: {e}")


def render_wizard():
    if st.session_state.get("wiz_step") not in SECTIONS:
        st.session_state["wiz_step"] = 1
    step = st.session_state["wiz_step"]
    flagged = st.session_state.get("wiz_flag", set())
    if st.session_state.pop("_toast_draft", False):
        st.toast("Draft saved in this session. Download it to continue on another day.", icon="💾")
    if st.session_state.pop("_toast_restored", False):
        st.toast("Draft restored.", icon="✅")
    left = len(missing_questions(collect_inputs()))
    done = 25 - left
    st.progress(done / 25, text=f"Step {step} of {TOTAL_STEPS}   |   {done} of 25 required answers")
    title, intro = SECTIONS[step]
    st.markdown(f'<div class="si-title"><span class="ic">{STEP_ICON[step]}</span>{title}</div>', unsafe_allow_html=True)
    st.caption(intro)

    if step == 1:
        example_picker()
        with st.expander("Draft and investor details"):
            st.file_uploader("Restore a downloaded draft (JSON)", type="json", key="draft_up", on_change=apply_uploaded_draft)
            st.button("Clear answers", on_click=clear_answers)
            st.text_input("Investor reference for report (optional)", key="investor_ref")

    still = {q.key for q in step_missing(step)}
    for q in [x for x in ALL_QUESTIONS if x.section == step and x.required]:
        render_question(q)
        if q.key in flagged and q.key in still:
            st.markdown(f":red[This question is required.]")
    optional = [x for x in ALL_QUESTIONS if x.section == step and not x.required]
    if optional:
        with st.expander("Optional details" if step == 1 else "Optional goal details and inflation (default 6%)"):
            for q in optional:
                render_question(q)
    if flagged & still:
        st.error(f"Please answer the {len(flagged & still)} highlighted required question(s) to continue.")
    goal_error = ""
    if step == 4:
        if st.session_state.get("q_goal_amount") == 0:
            goal_error = "Enter a goal amount greater than zero."
        elif st.session_state.get("q_invested") == st.session_state.get("q_monthly_contribution") == 0:
            goal_error = "Enter a positive starting amount or a monthly contribution."
        if goal_error:
            st.error(goal_error)
    if step == TOTAL_STEPS:
        miss_all = missing_questions(collect_inputs())
        st.markdown("**Review your answers.** Use Edit to change a section.")
        for sec, (stitle, _) in SECTIONS.items():
            qs = [q for q in ALL_QUESTIONS if q.section == sec]
            with st.expander(f"{STEP_ICON[sec]}  Section {sec}: {stitle}", expanded=False):
                rows = []
                for q in qs:
                    v = st.session_state.get(QKEY(q.key))
                    rows.append({"Q": q.display_num, "Question": q.text, "Your answer": ", ".join(v) if isinstance(v, list) else ("" if v is None else str(v))})
                st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
                st.button(f"Edit section {sec}", key=f"edit_sec_{sec}", on_click=goto, args=(P_ASMT, sec, "wizard"))
        if miss_all:
            st.warning("Still to answer: " + ", ".join(f"Q{q.display_num}" for q in miss_all) + ". Use the Edit buttons above.")
        else:
            st.success("All required questions are answered.")

    b1, b2, b3 = st.columns([1, 1, 1.4])
    b1.button("← Back", on_click=_back, disabled=step == 1, width="stretch")
    b2.button("Save draft", on_click=_save_draft, width="stretch")
    if step < TOTAL_STEPS:
        b3.button("Continue →", on_click=_continue, disabled=bool(goal_error), type="primary", width="stretch")
    else:
        b3.button("Calculate my profile", on_click=_calculate, type="primary", width="stretch", disabled=bool(missing_questions(collect_inputs())))
    st.caption("Answers autosave in this session" + (f" (draft saved {st.session_state['draft_saved_at']})" if st.session_state.get("draft_saved_at") else "")
               + ". Nothing is stored on the server unless you save an assessment with consent.")
    st.download_button("Download draft (JSON)", draft_json(), file_name="assessment_draft.json", mime="application/json", key="dl_draft")

# ------------------------------------------------------------------ compute the assessment (runs on every page)
inputs = collect_inputs()
missing = missing_questions(inputs)
risk, input_error = None, None
if st.session_state.get("calculated") and not missing:
    try:
        risk = assess(inputs)
    except ValidationError as e:
        input_error = str(e)

alloc = feas = goal = a = health = suit = crashes = impacts = shortlist_df = assumptions = None
if risk is not None:
    a, goal = inputs.answers, risk.goal
    tilt = st.session_state.get("tilt_v", 0.5)
    assumptions = {k: {"return": st.session_state.get(f"r_{k}", alloc_mod.DEFAULT_ASSUMPTIONS[k]["return"] * 100) / 100,
                       "vol": st.session_state.get(f"v_{k}", alloc_mod.DEFAULT_ASSUMPTIONS[k]["vol"] * 100) / 100} for k in ("equity", "debt", "cash")}
    alloc = alloc_mod.allocation_for(risk.profile, risk.liquidity_horizon, tilt)
    feas = assess_goal(risk, alloc, assumptions, a["shortfall_preference"])
    _pf = st.session_state.get("cr_pf", max(int(goal.current_investments), 100_000))
    _eq = st.session_state.get("cr_eq", 20) / 100
    _db = st.session_state.get("cr_debt", 0) / 100
    crashes = crash_mod.crash_table(_pf, alloc, debt_shock=_db)
    _timing = [0.0, goal.horizon_years / 2, max(goal.horizon_years - 1, 0.0)]
    impacts = [crash_mod.goal_impact(goal.current_investments, goal.monthly_contribution, goal.horizon_years, alloc, _eq, t, feas.target, assumptions, _db)
               for t in _timing]
    shortlist_df = shortlist(risk.profile, alloc).drop(columns=["Example schemes to research"])
    health = finance.health_snapshot(a)
    suit = assess_suitability(risk, feas, health)


def need_assessment(key: str = "need"):
    st.info("Complete the assessment first. It takes a few minutes, and your answers stay in this session.")
    st.button("Start assessment →", type="primary", on_click=goto, args=(P_ASMT, None, "wizard"), key=f"need_{key}")


def header(title: str, sub: str = ""):
    ref = st.session_state.get("investor_ref")
    if ref and not st.session_state.get("example_name"):
        st.caption(f"Investor · {ref}")
    st.markdown(f'<h1 class="si-hello">{html.escape(title)}</h1>', unsafe_allow_html=True)
    if sub:
        st.caption(sub)


def score_cards(risk):
    st.markdown(theme.kpi_cards_html([
        {"label": "Risk tolerance", "score": risk.tolerance, "level": risk.tolerance_level, "sub": "Comfort with market volatility"},
        {"label": "Risk capacity", "score": risk.capacity, "level": risk.capacity_level, "sub": "Financial ability to take risk"},
        {"label": "Risk required", "score": risk.required, "level": risk.required_level, "sub": "Return needed for your goal"}]),
        unsafe_allow_html=True)


def stats():
    try:
        conn = persistence.connect()
        s = persistence.dashboard_stats(conn, None if os.environ.get("SHOW_ALL_RUNS") == "1" else st.session_state["session_id"])
        runs = persistence.load_runs(conn, None if os.environ.get("SHOW_ALL_RUNS") == "1" else st.session_state["session_id"], 5)
        conn.close()
        return s, runs
    except Exception:
        return {"active_profiles": 0, "assessments": 0, "reviews_due": 0, "reports": 0}, pd.DataFrame()


def qa_table(sections):
    rows = []
    for q in ALL_QUESTIONS:
        if q.section in sections:
            v = st.session_state.get(QKEY(q.key))
            rows.append({"Question": f"{q.display_num}. {q.text}", "Answer": ", ".join(v) if isinstance(v, list) else ("—" if v is None else str(v))})
    return pd.DataFrame(rows)


def strategy_points():
    eq, de, ca = alloc.equity, alloc.debt, alloc.cash
    em = next((h for h in health if h["indicator"].lower().startswith("emergency")), None)
    pts = [f"Illustrative mix for the {risk.profile} profile: about {eq:.0%} equity, {de:.0%} debt, {ca:.0%} cash.",
           "Use the debt and cash part for stability and for money needed in the next few years.",
           "Keep an emergency fund of 6 to 12 months of essential expenses before adding risk." if not em or em["status"] != "Strong" else
           "Your emergency cover looks strong; keep it separate from investments.",
           f"Review the plan at least every {mon.REVIEW_MONTHS} months, or when income, goals or debts change."]
    return pts


if "score_context" in st.session_state and (risk is None or st.session_state["score_context"] != (risk.profile, float(risk.liquidity_horizon), repr(alloc))):
    for key in ("extra_sections_el", "extra_sections_sc", "extra_files_sc", "score_context"):
        st.session_state.pop(key, None)


CREDENTIAL = "Dhairya Anand · NISM Series V-A certified · Mutual Fund Distributors"
SCOPE = "Planning tool only. AMFI registration and EUIN are unverified here. No transactions or investment advice."


def plan_value(initial, sip, months, gross, ter):
    """Annual percentage inputs. Approximate TER drag and month-end contributions."""
    factor = (1 + (gross - ter) / 100) ** (1 / 12)
    balance = initial
    for _ in range(months):
        balance = balance * factor + sip
    return balance


def discussion_review():
    prefix = f"meeting_{st.session_state.get('review_revision', 0)}_"
    lines = ["## Investor discussion", CREDENTIAL, SCOPE]
    if st.session_state.get("example_name"):
        lines.append("Fictional example only.")
    st.caption(CREDENTIAL)
    st.caption(SCOPE)
    with st.expander("Direct vs Regular · compare plan costs"):
        st.write("Use both expense ratios for the same scheme, option and date. Regular plans include distribution costs. The gap does not measure the distributor's commission.")
        st.caption("[AMFI plan guide](https://www.amfiindia.com/investor/knowledge-center-info?zoneName=DirectPlan) · Use the AMC's published total expense ratios (TER).")
        left, right = st.columns(2)
        initial = left.number_input("Starting amount (₹)", min_value=0.0, value=float(goal.current_investments), key=prefix+"initial")
        sip = right.number_input("Monthly SIP (₹)", min_value=0.0, value=float(goal.monthly_contribution), key=prefix+"sip")
        months = left.number_input("Months", 1, 1200, min(1200, max(1, round(goal.horizon_years*12))), key=prefix+"months")
        gross = right.number_input("Assumed annual return before expenses (%)", -90.0, 50.0, value=None, key=prefix+"gross")
        direct = left.number_input("Direct TER (%)", 0.0, 9.0, value=None, format="%.4f", key=prefix+"direct")
        regular = right.number_input("Regular TER (%)", 0.0, 9.0, value=None, format="%.4f", key=prefix+"regular")
        code = left.text_input("AMFI scheme code for reference", max_chars=12, key=prefix+"code").strip()
        asof = right.date_input("TER as of", value=None, max_value=date.today(), key=prefix+"date")
        if None in (gross, direct, regular, asof) or not code:
            st.caption("Enter all fields to include this comparison in the report.")
        elif not code.isascii() or not code.isdigit() or int(code) == 0:
            st.warning("Enter a positive numeric scheme code.")
        elif regular <= direct:
            st.warning("Check the plan labels and figures. Regular TER should exceed Direct TER.")
        elif not (initial or sip):
            st.warning("Enter a starting amount or SIP.")
        else:
            dv, rv = [plan_value(initial, sip, months, gross, t) for t in (direct, regular)]
            note = ("Illustration only. Annual net return approximated as gross return minus TER, compounded monthly with month-end SIPs. Fixed rates. Taxes and exit loads excluded. Other projections are unchanged.")
            st.metric("Illustrative difference at the end", f"₹{dv-rv:,.2f}")
            st.write(f"Direct ₹{dv:,.2f} · Regular ₹{rv:,.2f}")
            st.caption(note)
            lines.extend(["## Plan costs (user inputs, unverified)",
                          f"Scheme reference {code}, TER dated {asof}. Starting INR {initial:,.2f}, monthly INR {sip:,.2f} for {months} months at {gross:g}% gross annually.",
                          f"Direct ({direct:g}% TER) INR {dv:,.2f}. Regular ({regular:g}% TER) INR {rv:,.2f}. Difference INR {dv-rv:,.2f}.", note])
    with st.expander("Discussion checklist · include status in report"):
        st.write(f"{suit.status} · {suit.headline}")
        st.caption("Manual notes for this report view. Download before leaving this section. Entries reset when you leave. Checks do not change suitability or authorise a sale.")
        checks = ["Goal, time horizon and cash needs discussed",
                  "Loss capacity and downside scenarios reviewed",
                  "Current scheme Riskometer and portfolio risks reviewed",
                  "Direct and Regular costs, commissions and conflicts explained",
                  "Exit load, lock-in and tax implications discussed"]
        done = [st.checkbox(item, key=prefix+str(i)) for i, item in enumerate(checks)]
        st.caption(f"{len(checks)-sum(done)} open · Next profile review {risk.next_review:%d %b %Y}")
        lines.append("## Discussion checklist (self-reported)")
        lines.extend(f"- {'Reviewed' if flag else 'Open'}: {item}" for item, flag in zip(checks, done))
    return "\n\n".join(lines)


def report_markdown(discussion):
    note = (f"equity {assumptions['equity']['return']:.1%} / debt {assumptions['debt']['return']:.1%} / cash {assumptions['cash']['return']:.1%} "
            f"assumed annual returns; volatilities {assumptions['equity']['vol']:.1%} / {assumptions['debt']['vol']:.1%} / {assumptions['cash']['vol']:.1%}; "
            f"inflation {goal.inflation_rate:.1%} (applied only if the goal rises with inflation).")
    extras = (st.session_state.get("extra_sections_pb", []) + st.session_state.get("extra_sections", []) + st.session_state.get("extra_sections_sc", [])
              + st.session_state.get("extra_sections_el", []) + st.session_state.get("extra_sections_mon", []))
    extras.append(discussion)
    return build_report(risk, alloc, feas, crashes, impacts, note, shortlist_df, st.session_state.get("fund_table"), st.session_state.get("data_note", ""),
                        st.session_state.get("investor_ref", ""), extras, suitability=suit, health=health, data_as_of=st.session_state.get("data_as_of", ""))


DATA_KINDS = {"real": ("🟢 Real historical NAV data", "Fetched from mfapi.in (AMFI NAVs); past performance does not predict future results."),
              "synthetic": ("🟠 Synthetic demonstration data", "Made-up numbers that only show how the tool works. Nothing here describes a real fund."),
              "upload": ("🔵 User-uploaded data", "Your own files; accuracy and plan/option consistency are your responsibility.")}



def data_kind(note: str) -> str:
    n = (note or "").upper()
    return "synthetic" if n.startswith("SYNTHETIC") else "upload" if n.startswith("USER-UPLOADED") else "real"


def kind_badge(note: str):
    label, text = DATA_KINDS[data_kind(note)]
    st.caption(f"{label}: {text}")


def show_compact(df, fmt: dict, core=None, n: int = 6, label: str = "metrics"):
    """Show the key 4-6 columns first; every other column sits in an expander."""
    cols = [c for c in (core or []) if c in df.columns] or list(df.columns[:n])
    cols = cols[:n]
    if len(df.columns) <= n:
        st.dataframe(df.style.format({k: v for k, v in fmt.items() if k in df.columns}, na_rep="n/a"), width="stretch")
        return
    st.dataframe(df[cols].style.format({k: v for k, v in fmt.items() if k in cols}, na_rep="n/a"), width="stretch")
    with st.expander(f"All {len(df.columns)} {label} (full table)"):
        st.dataframe(df.style.format({k: v for k, v in fmt.items() if k in df.columns}, na_rep="n/a"), width="stretch")


def score_mapping_rows(risk):
    from smart_investor.risk_engine import PROFILE_THRESHOLDS
    lows = [0] + list(PROFILE_THRESHOLDS)
    highs = list(PROFILE_THRESHOLDS) + [100]
    return [{"Score range": f"{lo:g} to under {hi:g}" if hi < 100 else f"{lo:g} to 100", "Profile": p, "Your result": "◀ here" if p == risk.profile else ""}
            for p, lo, hi in zip(PROFILES, lows, highs)]


def score_mapping_text(risk):
    low = "capacity" if risk.capacity <= risk.tolerance else "tolerance"
    return (f"Overall score {risk.overall:.1f} = the lower of capacity ({risk.capacity:.1f}) and tolerance ({risk.tolerance:.1f}), here {low}. "
            f"{risk.overall:.1f} falls in the band for {risk.profile}.")


def dq_panel(prefix: str, navs: dict, meta: dict, note: str):
    """Data-quality checks and provenance for the series just loaded."""
    if not navs:
        return []
    issues = []
    for n, s in navs.items():
        try:
            issues += dq.check_nav(n, s)
        except Exception:
            pass
    try:
        issues += dq.check_scheme_set(meta)
    except Exception:
        pass
    last = max((s.dropna().index[-1] for s in navs.values() if len(s.dropna())), default=None)
    prov = dq.provenance(note.split(".")[0][:120] if note else "unknown", next(iter(navs.values())))
    prov["kind"] = data_kind(note)
    st.session_state[f"dq_{prefix}"] = (dq.issues_table(issues), prov)
    if last is not None:
        st.session_state["data_as_of"] = last.date().isoformat()
    errs = [i for i in issues if i.severity == "error"]
    label = f"Data quality and source: {len(errs)} error(s), {len(issues) - len(errs)} other note(s)"
    with st.expander(label, expanded=bool(errs)):
        kind_badge(note)
        st.caption(f"Source: {prov['source']} · latest NAV date: {prov['as_of']} · retrieved {prov['retrieved_at']}")
        if issues:
            st.dataframe(dq.issues_table(issues), hide_index=True, width="stretch")
        elif prov["kind"] == "synthetic":
            st.info("No problems flagged, but this is synthetic data, so this says nothing about real investment data.")
        else:
            st.info("The automatic checks (gaps, stale dates, jumps, duplicates, short history) flagged nothing. This is not a validation of the data's accuracy; compare with the fund house or AMFI.")
    return issues


# ---- new body: overlap & concentration
def body_overlap():
    st.subheader("Overlap and concentration")
    st.caption("Upload actual scheme holdings to measure common positions and concentration.")
    up = st.file_uploader("Holdings CSV (columns: scheme, holding, weight, sector, as_of)", type="csv", key="ov_up")
    st.download_button("Download holdings template", ovl.HOLDINGS_TEMPLATE, file_name="holdings_template.csv", mime="text/csv", key="ov_tpl")
    if up is not None:
        try:
            hold = ovl.parse_holdings_csv(up)
            st.caption("Using your uploaded holdings.")
        except Exception as e:
            st.error(f"Could not read holdings: {e}")
            return
    else:
        return
    if hold.empty:
        st.warning("No holdings found.")
        return
    schemes = list(dict.fromkeys(hold["scheme"]))
    w0 = pd.DataFrame({"scheme": schemes, "weight %": [round(100 / len(schemes), 1)] * len(schemes)})
    w = st.data_editor(w0, hide_index=True, disabled=["scheme"], key=f"ov_edit_{'|'.join(schemes)[:50]}", width="stretch")
    tot = float(w["weight %"].sum())
    if tot <= 0:
        st.error("Weights must add to more than zero.")
        return
    weights = {r["scheme"]: float(r["weight %"]) / tot for _, r in w.iterrows()}
    om = ovl.pairwise_overlap(hold)
    st.plotly_chart(px.imshow(om, text_auto=".0%", zmin=0, zmax=1, color_continuous_scale=[theme.CARD, theme.SKY, theme.TEAL], title="Holding overlap between schemes"), theme=None, width="stretch")
    iss, sec = ovl.portfolio_exposure(hold, weights)
    c1, c2 = st.columns(2)
    c1.markdown("**Top issuer exposure**")
    c1.dataframe(iss.head(10).style.format("{:.1%}"), width="stretch")
    c2.markdown("**Sector exposure**")
    c2.dataframe(sec.style.format("{:.1%}"), width="stretch")
    flags = ovl.concentration_flags(iss, sec, om)
    for f in flags:
        st.warning(f)
    if not flags:
        st.success(f"No limit breached (issuer {ovl.ISSUER_LIMIT:.0%}, sector {ovl.SECTOR_LIMIT:.0%}, overlap {ovl.OVERLAP_HIGH:.0%}). Limits are illustrative.")


# ---- new body: monitoring
def body_monitoring():
    st.subheader("Monitoring: drift, progress and money-weighted return")
    st.caption("Alerts for review only. Nothing here is an instruction to buy or sell.")
    if sector_strategy.eligible(risk):
        st.caption("For a sector switch review, open MF Research → Sector switch review and compare your holding with same-sector peers.")
    else:
        st.caption("If you hold sector funds, review their fit with your current goal and diversified allocation before considering another concentrated fund.")
    target = {"equity": alloc.equity, "debt": alloc.debt, "cash": alloc.cash}
    st.markdown("**Current value of each sleeve (₹)**")
    c1, c2, c3 = st.columns(3)
    cur = {"equity": c1.number_input("Equity", 0, 1_000_000_000, int(goal.current_investments * alloc.equity), 10_000, key="mon_eq"),
           "debt": c2.number_input("Debt", 0, 1_000_000_000, int(goal.current_investments * alloc.debt), 10_000, key="mon_db"),
           "cash": c3.number_input("Cash", 0, 1_000_000_000, int(goal.current_investments * alloc.cash), 10_000, key="mon_ca")}
    drift = None
    if sum(cur.values()) > 0:
        drift = mon.allocation_drift(target, cur)
        show = drift.copy()
        show["Target"], show["Current"] = show["Target"].map("{:.1%}".format), show["Current"].map("{:.1%}".format)
        show["Drift (pp)"] = show["Drift (pp)"].map("{:+.1f}".format)
        st.dataframe(show, hide_index=True, width="stretch")
    total = sum(cur.values())
    prog = mon.goal_progress(float(total), feas.target, goal.horizon_years, goal.monthly_contribution, alloc_mod.portfolio_stats(alloc, assumptions)[0]) if total > 0 else None
    if prog:
        st.metric("Goal progress", prog["status"], f"{prog['progress']:.0%} of the value needed today")
    st.markdown("**Dated cash flows for XIRR** (investments positive, withdrawals negative)")
    st.caption("Add each real SIP/lump-sum/withdrawal with its date. The current value above is used as the closing valuation. Leave empty if you have no records.")
    tx0 = pd.DataFrame({"date": pd.Series([], dtype="datetime64[ns]"), "amount": pd.Series([], dtype="float")})
    tx = st.data_editor(tx0, num_rows="dynamic", hide_index=True, key="mon_tx_edit", width="stretch",
                        column_config={"date": st.column_config.DateColumn("Date"), "amount": st.column_config.NumberColumn("Amount (₹)")})
    xirr_val = None
    problem = mon.xirr_problem(tx, float(total), date.today())
    if problem:
        st.info("Insufficient cash-flow data for XIRR: " + problem)
    else:
        try:
            xirr_val = mon.portfolio_xirr(tx.dropna(), float(total), date.today())
            st.metric("XIRR (annualised, money-weighted)", f"{xirr_val:.1%}")
            st.caption(f"Based on {len(tx.dropna())} dated flow(s) plus a closing value of ₹{total:,.0f} on {date.today():%d %b %Y}. Past performance does not predict future returns.")
        except Exception as e:
            st.info(f"Insufficient or inconsistent cash-flow data: {e}")
    last = st.date_input("Date of your last review", value=date.today(), key="mon_last")
    trig = mon.review_triggers({}, {}, drift, last)
    for t in trig:
        st.warning(t)
    if not trig:
        st.success("No review triggers raised.")
    st.session_state["extra_sections_mon"] = [monitoring_section(drift, prog, trig, xirr_val)]


# ---- new body: debt stress
def body_debt():
    st.subheader("Debt fund stress test")
    st.caption("Duration-based approximation: price change ≈ −duration × change in yield. Enter the fund's modified duration and credit mix from its factsheet.")
    c1, c2 = st.columns(2)
    dur = c1.number_input("Modified duration (years)", 0.0, 15.0, 3.0, 0.1, key="ds_dur")
    share = c2.slider("Non-sovereign (credit-exposed) share %", 0, 100, 40, key="ds_share") / 100
    t = cmx.debt_stress_table(dur, credit_share_exposed=share)
    st.dataframe(t.style.format({"Approx. price change": "{:+.2%}"}), hide_index=True, width="stretch")
    st.caption("YTM is not scored. These are illustrations, not forecasts; convexity and spread-duration are ignored.")


def sector_switch_panel(navs, results, source):
    st.markdown("#### When to review a switch")
    st.caption("Select your existing fund from the comparison above. Include it among your picks even if it ranks last.")
    holding = st.selectbox("Fund you currently hold", list(results.index), index=None,
                           placeholder="Select a holding", key="held_" + source)
    if not holding:
        return
    review = sector_strategy.switch_review(navs, results, holding)
    passing = review[review["Review now"]]
    as_of = pd.Timestamp(results.at[holding, "As of"])
    next_check = (as_of + pd.DateOffset(months=3)).strftime("%d %b %Y")
    if passing.empty:
        st.info(f"No switch signal for {holding}. Review again around {next_check}, or sooner if your goal or the fund mandate changes.")
    else:
        st.markdown("**Review now · compare before switching**")
        for _, row in passing.iterrows():
            st.write(f"{holding} → {row['Alternative']}")
            st.caption(f"3Y annualised lead of {row['3Y lead (pp)']:.2f} percentage points. Longest dry period was {row['Dry days saved']} days shorter.")
        st.warning("Check each purchase or SIP instalment for lock-in, exit load and tax impact. Compare ongoing expenses and holdings overlap. A review signal does not predict future gains or place a trade.")
        st.caption(f"If you defer, check again around {next_check}.")
    st.caption("Illustrative rule using three-year returns today and 3, 6 and 9 months earlier. The peer must lead at the latest NAV and at least three of four overlapping checkpoints, have a higher five-year CAGR and score, a shorter longest dry period and no deeper drawdown. pp means percentage points. Negative dry days saved means a longer wait.")
    st.dataframe(review.style.format({"3Y lead (pp)": "{:+.2f}", "5Y lead (pp)": "{:+.2f}"}),
                 hide_index=True, width="stretch")
    review["NAV date"] = as_of.date()
    review["Next review"] = next_check
    st.download_button("Download switch review", review.to_csv(index=False), "sector_switch_review.csv",
                       "text/csv", key="switch_csv_" + source)


def sector_results(navs, source):
    try:
        results, exclusions = sector_strategy.compare(navs)
    except ValueError as exc:
        st.warning(str(exc))
        return
    for name, reason in exclusions.items():
        st.caption(f"{name} — {reason}")
    if results.empty:
        st.info("No eligible sector funds with five years of recent daily NAVs.")
        return
    st.caption(f"{source} · Five years ending {results['As of'].iloc[0]}. Sector concentration can amplify losses. Past returns do not predict recovery.")
    if len(results) < 2:
        st.info("One eligible fund. Add another peer for a relative ranking.")
    fmt = {c: "{:.2%}" for c in results if c not in ("Rank", "Score", "As of") and "(days)" not in c}
    if "Score" in results:
        fmt["Score"] = "{:.2f}"
    st.dataframe(results.style.format(fmt), width="stretch")
    st.caption("Below peak counts calendar days from a high until recovery or the latest NAV. Negative 1Y windows measures how often the trailing year lost money. Both measures use only the five-year window.")
    with st.expander("How the sector score works"):
        st.write("Illustrative peer percentiles out of 100. Shorter waits and fewer negative windows score higher. A smaller peak-to-trough loss also scores higher.")
        st.write(" · ".join(f"{k} {w:.0%}" for k, w in sector_strategy.WEIGHTS.items()))
    st.download_button("Download sector returns and dry periods", results.to_csv(),
                       "sector_fund_history.csv", "text/csv", key="download_" + source)
    if len(results) >= 2:
        sector_switch_panel(navs, results, source)


def sector_candidates():
    st.markdown("**Sectoral funds · optional equity research**")
    st.caption("High risk tolerance, a Moderately Aggressive or Aggressive profile and at least seven years before withdrawal qualify you for this comparison. Your allocation stays unchanged.")
    catalog = get_catalog()
    if catalog is None:
        st.info("Live directory unavailable. Upload NAVs in Fund scorecard and enter Sectoral as the category.")
        return
    candidates = sch.filter_catalog(catalog, category="Sectoral / Thematic", plan="Direct", growth_only=True)
    sectors = sorted(set(candidates["sector"]) - {"General"})
    if not sectors:
        st.info("No sector candidates available in the directory.")
        return
    sector = st.selectbox("Compare a sector", sectors, index=None, placeholder="Choose a sector")
    if not sector:
        return
    options = {f"{r.name} ({r.code})": r.code for r in candidates[candidates.sector == sector].itertuples()}
    picks = st.multiselect("Direct Growth candidates", list(options), key="sector_picks_" + sector)
    st.caption("Names are used to identify candidates. Check each scheme mandate before comparing.")
    if not picks or not st.checkbox("I verified these Growth funds invest in the same sector",
                                    key="sector_confirm_" + repr(picks)):
        return
    navs = {}
    for name in picks:
        try:
            nav, meta = dl.fetch_nav(options[name])
        except Exception:
            st.warning(f"{name} — NAV history unavailable.")
            continue
        if not sector_strategy.sector_category(meta.get("category") or ""):
            st.caption(f"{name} — sectoral category could not be confirmed.")
            continue
        navs[name] = nav
    sector_results(navs, "mfapi.in · " + sector)


def profile_scorecard(sub, fs, bench, meta, inflation, rf, issues, note):
    if risk is None:
        st.info("Complete Risk Assessment to rank funds against your profile.")
        return
    entered = fs.drop_duplicates("fund").set_index("fund")["category"].fillna("").astype(str)
    cats = {n: meta.get(n, {}).get("category") or entered.get(n, "") for n in sub}
    problem = strategy.peer_problem(sub, cats)
    if problem:
        st.warning(problem)
        return
    category = next(iter(cats.values()))
    if sector_strategy.sector_category(category):
        if not sector_strategy.eligible(risk):
            st.info("Sectoral ranking requires High tolerance, at least a Moderately Aggressive profile and seven years before withdrawal.")
            return
        if st.checkbox("I verified the same sector, plan type and Growth option", key="sector_score_" + repr(list(cats.items()))):
            sector_results(sub, note)
        return
    group = fsc.group_of(category)
    years = float(risk.liquidity_horizon)
    st.markdown(f"**{risk.profile} · {years:g} years · {category} · {group.title()} model**")
    if group == "other":
        st.info("Specialist funds require separate research. Use manual comparison.")
        return
    if group == "passive" and any(fsc.group_of(n) in ("debt", "other") for n in sub):
        st.info("This tracking model supports domestic equity index funds only.")
        return
    label = "I verified the category, matching plan type and Growth options"
    if group == "passive":
        label += ", the same domestic equity index and its matching benchmark"
    elif bench is not None:
        label += " and the shared benchmark"
    if not st.checkbox(label, key="peers_" + repr((list(cats.items()), bench is not None))):
        return
    table = fsc.extended_table(sub, fs, bench, inflation, rf)
    checks, scores, weights = strategy.screen(table, category, group, issues, alloc, years, risk.profile)
    context = f"{note} | {risk.profile}, {years:g} years, {category}, {group} model"
    st.markdown("**Eligibility and reasons**")
    st.dataframe(checks.reset_index(), hide_index=True, width="stretch")
    st.session_state["extra_sections_el"] = [eligibility_section(checks, context, dq.issues_table(issues) if issues else None)]
    files = {"eligibility.csv": checks.reset_index(), "fund_scorecard_raw.csv": table.reset_index(),
             "strategy_weights.csv": pd.Series(weights, name="Weight").rename_axis("Theme").reset_index()}
    st.session_state["extra_files_sc"] = files
    st.session_state["score_context"] = (risk.profile, years, repr(alloc))
    with st.expander("Strategy weights and underlying metrics"):
        st.write(" · ".join(f"{k} {v:.1%}" for k, v in weights.items()))
        st.dataframe(table.rename(columns=fsc.LABELS), width="stretch")
    st.caption("Illustrative weights. Scores compare selected peers over their available histories, which may differ. Missing themes are excluded and remaining weights rescaled. Minimum theme coverage is 60%.")
    if scores.empty:
        st.info("At least two eligible peers with sufficient comparable data are needed.")
        return
    scores = scores[["Rank", "Overall score", "Data coverage", *weights]]
    st.dataframe(scores.style.format("{:.1f}", na_rep="—").format({"Rank":"{:.0f}", "Data coverage":"{:.0%}"}), width="stretch")
    files["fund_scorecard.csv"] = scores.reset_index()
    st.session_state["extra_sections_sc"] = [scorecard_section(scores, sc.flags(table.loc[scores.index]), context)]
    st.download_button("Download profile ranking", scores.to_csv(), "profile_ranking.csv", "text/csv")


# ---- new body: focused picks (equity vs debt side by side)
def body_focused():
    st.subheader("Focused picks: long-term equity and short-term debt, side by side")
    st.warning("Fund CATEGORIES to research, not named funds to buy. Returns are editable planning assumptions, not forecasts. " + VERIFY_NOTE)
    c1, c2, c3 = st.columns(3)
    lump = c1.number_input("Lump sum (₹)", 0, 100_000_000, 500_000, 10_000, key="fp_lump")
    sip = c2.number_input("Monthly SIP (₹)", 0, 10_000_000, 0, 1_000, key="fp_sip")
    years = c3.number_input("Money needed in (years)", 0.5, 40.0, float(risk.liquidity_horizon) if risk is not None else 10.0, 0.5, key="fp_years")
    d1, d2, d3, d4 = st.columns(4)
    excl = d1.checkbox("No debt / liquid in my long-term portfolio", True, key="fp_excl")
    elss = d2.checkbox("Include a tax-saving (ELSS) fund", True, key="fp_elss")
    nmax = d3.selectbox("Number of funds (long term)", [5, 6], index=1, key="fp_n")
    prof = risk.profile if risk is not None else d4.selectbox("Risk profile", list(PROFILES), index=2, key="fp_prof")
    if lump + sip <= 0:
        st.info("Enter a lump sum and/or a monthly SIP.")
        return
    mode = fp_mod.horizon_mode(years)
    st.markdown(f"**Your horizon ({years:g} years) is {'long term' if mode == 'long' else 'medium term' if mode == 'medium' else 'short term'}.** "
                + {"long": "Equity-focused funds suit goals 5+ years away.", "medium": "A mix of hybrid and short-debt funds suits 3 to 5 years.",
                   "short": "Debt funds suit money needed within 3 years."}[mode])
    eq_rows, eq_notes = fp_mod.pick(prof, max(years, fp_mod.LONG_YEARS), excl, elss, nmax, lump, sip)     # the equity side, always long-term style
    db_rows, db_notes = fp_mod.pick(prof, min(years, 2.9), False, False, 3, lump, sip)                   # the debt side, short-term style
    eq_h, db_h = fp_mod.to_holdings(eq_rows, lump, sip), fp_mod.to_holdings(db_rows, lump, sip)
    left, right = st.columns(2)
    for col, title, h, notes in ((left, "Equity side (long term, 5+ years)", eq_h, eq_notes), (right, "Debt side (short term, under 3 years)", db_h, db_notes)):
        with col:
            st.markdown(f"#### {title}")
            t = h[["Category", "Weight", "Lump sum (₹)", "Monthly SIP (₹)"]].copy()
            t["Directory search"] = [CATEGORIES[k].search for k in h["key"]]
            st.dataframe(t.style.format({"Weight": "{:.0%}", "Lump sum (₹)": "₹{:,.0f}", "Monthly SIP (₹)": "₹{:,.0f}"}), hide_index=True, width="stretch")
            for n in notes:
                st.caption("• " + n)
    infl = st.number_input("Inflation % (today's-money values)", 0.0, 15.0, 6.0, 0.5, key="fp_infl") / 100
    pe, pdb = pb.projection_table(eq_h, pb.HORIZONS, infl), pb.projection_table(db_h, pb.HORIZONS, infl)
    cmp_ = pd.DataFrame({"Horizon (years)": pe["Horizon (years)"], "Invested (₹)": pe["Invested (₹)"],
                         "Equity side: low (₹)": pe["Low case (₹)"], "Equity side: base (₹)": pe["Base case (₹)"], "Equity side: high (₹)": pe["High case (₹)"],
                         "Debt side: low (₹)": pdb["Low case (₹)"], "Debt side: base (₹)": pdb["Base case (₹)"], "Debt side: high (₹)": pdb["High case (₹)"]})
    st.markdown("**What each side could grow to (before tax)**")
    st.dataframe(cmp_.style.format({c: "₹{:,.0f}" for c in cmp_.columns if "(₹)" in c}), hide_index=True, width="stretch")
    bar = go.Figure()
    bar.add_bar(x=cmp_["Horizon (years)"].astype(str) + "y", y=cmp_["Debt side: base (₹)"], name="Debt side (base)", marker_color=theme.SKY)
    bar.add_bar(x=cmp_["Horizon (years)"].astype(str) + "y", y=cmp_["Equity side: base (₹)"], name="Equity side (base)", marker_color=theme.TEAL)
    bar.update_layout(barmode="group", height=300, yaxis_title="₹", margin=dict(t=20))
    st.plotly_chart(bar, theme=None, width="stretch")
    st.caption("Equity's higher assumed return comes with deep temporary falls; over 1-3 years it can end below debt or even below what you put in. "
               "The low case is a typical range, not a worst case.")
    st.markdown("#### Tax notes")
    for n in fp_mod.TAX_NOTES:
        st.write("• " + n)
    st.caption("Checked against [ClearTax: how mutual funds are taxed](https://cleartax.in/s/different-mutual-funds-taxed), which is not an official source.")
    sel = eq_h if mode == "long" else db_h if mode == "short" else None
    st.session_state["extra_sections_pb"] = [portfolio_section(prof, eq_h if sel is None else sel, pe if sel is None or sel is eq_h else pdb, float(lump), float(sip))]

# ================================================================== PAGES
if st.session_state.get("example_name"):
    st.caption("Fictional example · " + st.session_state["example_name"])
    with st.container(horizontal=True):
        st.button("Return to my answers", key="cta_restore_own", on_click=restore_assessment)
        if PAGE != P_ASMT or st.session_state.get("wiz_step") != 1:
            st.button("Change example", key="cta_change_example", on_click=goto, args=(P_ASMT, 1, "wizard"))

if PAGE == P_DIRECTORY:
    header("Fund Directory", "Indian mutual funds by scheme code, AMC and published NAV date.")
    directory(get_catalog, shortlist_df, P_CMP, P_RESEARCH)
elif PAGE == P_DASH:
    s, runs = stats()
    if theme.NAME == "glass":
        ocean.dashboard(st, risk, alloc, feas, suit, goto)
        if risk is None:
            example_picker()
            with st.expander("Assumptions and limitations"):
                st.write(DISCLAIMER)
    elif risk is None:
        st.markdown(theme.landing_html(), unsafe_allow_html=True)
        with st.container(horizontal=True):
            st.button("Resume assessment" if st.session_state.get("wiz_step") else "Start assessment", type="primary", on_click=goto, args=(P_ASMT, None, "wizard"), key="cta_start")
            st.button("Browse funds", on_click=goto, args=(P_DIRECTORY,), key="cta_directory")
        example_picker()
        st.caption("For planning only. Fund returns can vary and losses are possible.")
        with st.expander("Assumptions and limitations"):
            st.write(DISCLAIMER)
    else:
        header("Investor overview", f"{risk.profile} profile · {risk.overall:.0f}/100" + (" · provisional" if risk.provisional else ""))
        score_cards(risk)
        st.markdown(f"**{suit.status}** · {suit.headline}")
        st.caption(f"Next review · {risk.next_review:%d %b %Y}")
        with st.container(horizontal=True):
            st.button("Review my profile", on_click=goto, args=(P_PROFILE,), type="primary")
            st.button("View report", on_click=goto, args=(P_REPORT,), key="cta_report")
    st.caption(CREDENTIAL)
    st.caption(SCOPE)
    if not runs.empty or any(s.values()):
        with st.expander("Saved activity"):
            for col, (title, field) in zip(st.columns(4), [("Profiles","active_profiles"), ("Assessments","assessments"), ("Reviews due","reviews_due"), ("Reports","reports")]):
                col.metric(title, s[field])
            if not runs.empty:
                st.dataframe(runs[["created_at", "profile", "capacity", "tolerance", "required"]], hide_index=True, width="stretch")

elif PAGE == P_ASMT:
    if input_error:
        st.error(input_error)
    header("Risk Assessment")
    if risk is not None:
        st.success("You have a calculated profile.")
        st.button("View Risk Profile →", on_click=goto, args=(P_PROFILE,), key="cta_to_profile")
    render_wizard()

elif PAGE == P_PROFILE:
    if risk is None:
        header("Risk Profile", "Tolerance, capacity and required return, shown separately with explanations.")
        if input_error:
            st.error(input_error)
        need_assessment("profile")
    else:
        header(risk.profile + (" · provisional" if risk.provisional else ""),
               f"Risk profile · {risk.overall:.0f}/100 · {risk.confidence.lower()} confidence")
        with st.container(horizontal=True):
            st.button("Edit answers", on_click=goto, args=(P_ASMT, 1, "wizard"), key="res_edit")
            st.button("View report", on_click=goto, args=(P_REPORT,), key="res_report", type="primary")
        score_cards(risk)
        st.caption("The lower of capacity and tolerance sets your risk limit. Questionnaire weights are illustrative.")
        with st.expander("How your score was calculated"):
            st.write(risk.rule)
            left, right = st.columns([1, 2])
            left.plotly_chart(theme.gauge_fig(risk.overall), theme=None, width="stretch")
            right.dataframe(pd.DataFrame(score_mapping_rows(risk)), hide_index=True, width="stretch")
            st.caption(score_mapping_text(risk))
            for key in ("tolerance", "capacity", "required"):
                st.markdown(f"**Risk {key} · {getattr(risk, key):.0f}/100**")
                for line in risk.explanations[key]:
                    st.write("• " + line)
            for code, message in zip(risk.codes, risk.warnings):
                if code == "SHORT_FORM":
                    st.caption(message)
        critical = {"LOW_EMERGENCY_RESERVE", "HIGH_DEBT", "GOAL_UNREALISTIC"}
        notes = []
        for code, message in zip(risk.codes, risk.warnings):
            if code in critical:
                st.error(message)
            elif code != "SHORT_FORM":
                notes.append(message)
        if not feas.feasible:
            notes.append(f"Projected shortfall of ₹{feas.shortfall:,.0f}. Review contributions and timing under Goal.")
        if notes:
            st.warning("\n\n".join(notes))
        if risk.mismatch and not notes:
            st.caption("Review your goal and the answers behind your lower score.")
        t_goal_p, t_hz, t_next, t_cat = st.tabs(["Goal", "Liquidity", "Next steps", "Fund mix"])
        with t_goal_p:
            # 4. goal feasibility and assumptions
            st.markdown("#### Goal and allocation")
            c1, c2 = st.columns(2)
            with c1:
                pie = px.pie(names=["Equity", "Debt", "Cash"], values=[alloc.equity, alloc.debt, alloc.cash], hole=0.55, color_discrete_sequence=[theme.TEAL, theme.SKY, theme.TEAL_LIGHT])
                pie.update_layout(height=260, margin=dict(t=10, b=10))
                st.plotly_chart(pie, theme=None, width="stretch")
                st.caption("Illustrative allocation for the profile; assumptions can be edited on the Portfolio Builder page.")
            with c2:
                st.metric("Goal feasibility", feas.label, delta="base case reaches target" if feas.feasible else f"shortfall ₹{feas.shortfall:,.0f}", delta_color="normal" if feas.feasible else "inverse")
                st.write(f"Target ₹{goal.goal_amount:,.0f} today" + (f" → **₹{feas.target:,.0f}** in {goal.horizon_years:g} years at {goal.inflation_rate:.0%} inflation" if goal.inflation_linked else " (fixed amount)"))
                if risk.required_return is not None:
                    st.write(f"Return needed: **{risk.required_return:.1%} a year**.")
                if feas.levers:
                    with st.expander("Ways to adjust the plan"):
                        for lever in feas.levers:
                            st.write("• " + lever)
        with t_hz:
            # 5. horizon and liquidity
            st.markdown("#### Horizon and liquidity")
            st.write(f"Effective horizon used for the risk ceiling: **{risk.liquidity_horizon:g} years** (the shorter of the time band and the exact goal years).")
            for t in risk.caps_applied:
                st.write("• " + t)
            # 6. data gaps
            st.markdown("#### Data gaps")
            if risk.data_gaps:
                st.caption("These answers were left out of the scores (not counted as zero). Answering them would raise confidence.")
                for g in risk.data_gaps:
                    st.write("• " + g)
            else:
                st.write("No data gaps.")
            st.caption(f"Coverage of weighted questions: capacity {risk.coverage['capacity']:.0%}, tolerance {risk.coverage['tolerance']:.0%}.")
        with t_next:
            # 7. next steps and review date
            st.markdown("#### Next steps")
            st.markdown(f'<div class="si-panel"><h4>Next review: {risk.next_review:%d %b %Y}</h4>In {risk.review_months} months' +
                        (": " + "; ".join(risk.review_reasons) if risk.review_reasons else ", or sooner if income, goals, debts or dependants change.") + '</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="si-panel"><h4>Suitability status: {suit.status}</h4>{suit.headline}</div>', unsafe_allow_html=True)
            for r in suit.reasons:
                st.write("• " + r)
            if suit.actions:
                st.caption("Options to consider (none is guaranteed): " + " · ".join(suit.actions))
        with t_cat:
            st.markdown(theme.tiers_html(shortlist_df), unsafe_allow_html=True)
            st.caption("Illustrative mix by risk tier. These are not scheme ratings.")
            st.button("Explore schemes for this profile", key="cta_profile_dir", on_click=goto, args=(P_DIRECTORY,))
            st.warning(VERIFY_NOTE)
            st.markdown(theme.category_table_html(shortlist_df), unsafe_allow_html=True)
            with st.expander("Category details"):
                show = shortlist_df.copy()
                show["Portfolio weight"] = show["Portfolio weight"].map(lambda x: f"{x:.1%}")
                st.dataframe(show, width="stretch", hide_index=True)
            with st.expander("Score breakdown by question"):
                labels = {q.key: q.label for q in ALL_QUESTIONS}
                labels["horizon"] = "Time horizon (effective)"
                st.dataframe(pd.Series({labels[k]: v for k, v in risk.breakdown.items()}, name="score (0-100)").to_frame(), width="stretch")
            with st.expander("Risks, costs, data dates and disclosures"):
                st.write("Equity can fall sharply; debt and cash can also lose value. Costs (expense ratio, exit load, taxes) reduce returns and are not in these projections.")
                st.write(f"Methodology version {METHODOLOGY_VERSION}; questionnaire version {QUESTIONNAIRE_VERSION}; calculated {date.today():%d %b %Y}.")
                for d in DISCLOSURES:
                    st.write("• " + d)


elif PAGE == P_FIN:
    header("Financial Health", "Income, expenses, liabilities, emergency reserves and investable surplus, from your banded answers.")
    if risk is None:
        need_assessment("fin")
    else:
        st.dataframe(pd.DataFrame(health).rename(columns={"indicator": "Indicator", "display": "Reading", "status": "Status", "note": "Basis"}), hide_index=True, width="stretch")
        st.caption("Readings use mid-points of the bands you chose, so they are approximate. Enter exact income and expenses in the goal details for sharper figures.")
        if st.session_state.get(QKEY("essential_expenses")):
            st.metric("Six months of essential expenses", f"₹{6 * st.session_state[QKEY('essential_expenses')]:,.0f}")
        st.button("Edit financial answers", on_click=goto, args=(P_ASMT, 2, "wizard"), key="fin_edit")

elif PAGE == P_REPORT:
    header("Your detailed report", "Risk, financial health, goals and portfolio scenarios")
    if risk is None:
        need_assessment()
    else:
        choices = ['Report & export', 'Risk analysis', 'Liquidity', 'Financial health', 'Goals & objectives', 'Strategy']
        view = st.selectbox("Report section", choices, key="report_view")
        if view == "Risk analysis":
            r1, r2 = st.columns([1.2, 1])
            with r1:
                st.markdown("**Risk breakdown**")
                st.plotly_chart(theme.radar_fig({"Risk tolerance": risk.tolerance, "Risk capacity": risk.capacity, "Risk required": risk.required,
                                                 "Overall": risk.overall}), theme=None, width="stretch")
            with r2:
                st.markdown(f'<div class="si-panel"><h4>Illustrative allocation</h4><span class="si-pill">{risk.profile}</span><p style="margin-top:10px">'
                            f'A {risk.profile.lower()} mix of about {alloc.equity:.0%} equity, {alloc.debt:.0%} debt and {alloc.cash:.0%} cash matches your profile and horizon. '
                            'It is a starting point for research, not an instruction.</p></div>', unsafe_allow_html=True)
                d = px.pie(names=["Equity funds", "Debt funds", "Cash"], values=[alloc.equity, alloc.debt, alloc.cash], hole=0.6, color_discrete_sequence=[theme.TEAL, theme.SKY, theme.TEAL_LIGHT])
                d.update_layout(height=240, margin=dict(t=10, b=10))
                st.plotly_chart(d, theme=None, width="stretch")
            summary = pd.DataFrame([
                ["Risk Tolerance", f"{risk.tolerance_level} ({risk.tolerance:.0f})", " ".join(risk.explanations["tolerance"][1:]) or "-"],
                ["Risk Capacity", f"{risk.capacity_level} ({risk.capacity:.0f})", " ".join(risk.explanations["capacity"][1:]) or "-"],
                ["Risk Required", f"{risk.required_level} ({risk.required:.0f})", " ".join(risk.explanations["required"])],
                ["Overall Risk Profile", risk.profile, f"Capacity-based: {risk.capacity_profile}; tolerance-based: {risk.tolerance_profile}"]],
                columns=["Assessment", "Result", "Explanation / notes"])
            with st.expander("Detailed explanation"):
                st.table(summary.set_index("Assessment"))
        if view == "Liquidity":
            st.dataframe(qa_table({2}), hide_index=True, width="stretch")
        if view == "Financial health":
            st.dataframe(pd.DataFrame(health).rename(columns={"indicator": "Indicator", "display": "Reading", "status": "Status", "note": "Basis"}), hide_index=True, width="stretch")
            st.caption("Band mid-points are used where you answered in ranges, so readings are approximate.")
            st.dataframe(qa_table({1}), hide_index=True, width="stretch")
        if view == "Goals & objectives":
            g1, g2, g3 = st.columns(3)
            g1.metric("Goal amount entered", f"₹{goal.goal_amount:,.0f}")
            g2.metric("Time horizon", f"{goal.horizon_years:g} years")
            g3.metric("Return needed", f"{risk.required_return:.1%} a year" if risk.required_return is not None else "Not realistic")
            st.dataframe(qa_table({4, 5}), hide_index=True, width="stretch")
        if view == "Strategy":
            s1, s2 = st.columns([1.5, 1])
            with s1:
                st.markdown('<div class="si-panel"><h4>💡 Investment scenarios to discuss</h4><ul class="si-check">' +
                            "".join(f"<li>{p}</li>" for p in strategy_points()) + "</ul></div>", unsafe_allow_html=True)
            with s2:
                st.markdown(f'<div class="si-panel"><h4>Your financial goal</h4>Goal: ₹{goal.goal_amount:,.0f} (today)<br>Time horizon: {goal.horizon_years:g} years<br>'
                            + (f"Return needed: {risk.required_return:.1%} a year" if risk.required_return is not None else "Return needed: not realistic") + "</div>", unsafe_allow_html=True)
            st.markdown("**Review triggers**")
            for x in REVIEW_TRIGGER_TEXT:
                st.write("• " + x)
        if view == "Report & export":
            md = report_markdown(discussion_review())
            with st.expander("Preview the full report", expanded=False):
                st.markdown(md)
            d1, d2, d3 = st.columns(3)
            try:
                if not PDF_AVAILABLE:
                    raise RuntimeError("Install reportlab to enable PDF export.")
                d1.download_button("⬇ Download PDF", markdown_to_pdf(md), file_name=f"risk_profile_{date.today():%Y%m%d}.pdf", mime="application/pdf", type="primary", key="dl_pdf")
            except Exception as e:
                d1.error(f"PDF could not be built: {e}")
            d2.download_button("Download Markdown", md, file_name="risk_profile_report.md", mime="text/markdown", key="dl_md")
            bundle = build_bundle(risk, alloc, crashes, st.session_state.get("fund_table"), st.session_state.get("export_navs"), st.session_state.get("export_years"),
                                  st.session_state.get("export_roll", 3), st.session_state.get("data_note", ""), feas, impacts, shortlist_df,
                                  {**st.session_state.get("extra_files_pb", {}), **st.session_state.get("extra_files", {}), **st.session_state.get("extra_files_sc", {})})
            d3.download_button("Power BI data (zip)", bundle, file_name="powerbi_data.zip", mime="application/zip", key="dl_bi")
            if st.session_state.get("example_name"):
                st.caption("Example profiles are excluded from your saved assessments.")
            else:
                st.markdown("**Save this assessment**")
                st.checkbox("I agree to store my scores and this report (no name, contact or ID details) in this app's database so I can see them later.", key="consent_ok")
                if st.button("Save assessment and report", disabled=not st.session_state.get("consent_ok"), key="save_all"):
                    conn = persistence.connect()
                    sid = st.session_state["session_id"]
                    persistence.record_consent(conn, sid, "Store scores and report; no personal identifiers")
                    persistence.save_run(conn, sid, risk, alloc.equity, st.session_state.get("investor_ref", ""))
                    persistence.save_report(conn, sid, f"{risk.profile} profile, {date.today():%d %b %Y}", md)
                    conn.close()
                    st.success("Saved. Find it under Saved & Profiles.")

elif PAGE in (P_RESEARCH, P_CMP):
    if PAGE == P_RESEARCH:
        header("Fund research", "Check the NAV date before comparing schemes.")
        choices = ['Fund categories', 'Sectors & dry periods', 'Fund scorecard', 'Data quality']
        if sector_strategy.eligible(risk):
            choices.insert(1, "Sector switch review")
        view = st.selectbox("Research tool", choices, key="research_view")
        if view == "Sector switch review":
            sector_candidates()
    else:
        header("Fund Comparison", "Side-by-side comparison of comparable schemes (same category, plan type and option).")
    if PAGE == P_RESEARCH:
        if view == "Fund categories":
            st.button("Browse matching funds in Fund Directory", key="cta_research_dir", on_click=goto, args=(P_DIRECTORY,))
            if risk is None:
                need_assessment('cat')
            else:
                sl = shortlist_df
                st.subheader(f"Fund categories to research for the {risk.profile} profile")
                st.warning(VERIFY_NOTE)
                show = sl.copy()
                show["Portfolio weight"] = show["Portfolio weight"].map(lambda x: f"{x:.1%}")
                st.dataframe(show, width="stretch", hide_index=True)
                st.caption(f"Weights follow the illustrative allocation (equity {alloc.equity:.0%} / debt {alloc.debt:.0%} / cash {alloc.cash:.0%}). "
                           "Use the 'Live search term' on the Fund comparison tab to pull real NAV data and compare funds in the same category.")

                with st.expander("Single-fund alternatives and selection notes"):
                    st.dataframe(hybrid_alternatives(risk.profile).drop(columns=["Example schemes to research"]), width="stretch", hide_index=True)
                    notes = ["Prefer Direct plans for lower cost, and compare funds only within the same category.",
                             "A short horizon or an emergency fund below 3 months should be fixed before adding equity funds."]
                    if "Regular income" in (a.get("purposes") or []):
                        notes.append("You selected regular income: debt and hybrid categories fit income needs better than growth-oriented equity; "
                                     "note that mutual-fund returns are not guaranteed and income is taxable.")
                    for n in notes:
                        st.write("• " + n)
                with st.expander("All five profiles at a glance"):
                    st.dataframe(profile_matrix(), width="stretch", hide_index=True)

    if PAGE == P_CMP:
        st.subheader("Mutual-fund comparison")
        for key in ("fund_table", "export_navs", "data_note", "dq_fund"):
            st.session_state.pop(key, None)
        navs, bench, meta, data_note = pick_data("fund", "fund")
        dq_panel("fund", navs, meta, data_note)

        if len(navs) >= 1:
            # Default to funds in the same category as the first fund, so the first view is like-for-like.
            first_cat = meta.get(next(iter(navs)), {}).get("category", "")
            same_cat = [n for n in navs if first_cat and meta.get(n, {}).get("category") == first_cat]
            default_funds = same_cat if len(same_cat) >= 2 else list(navs)[:4]
            names = st.multiselect("Funds to compare", list(navs), default=default_funds)
            c1, c2, c3 = st.columns(3)
            years = c1.selectbox("Evaluation window (years)", [1, 3, 5], index=1)
            rf = c2.number_input("Risk-free rate %", 0.0, 15.0, fa.DEFAULT_RF * 100, 0.25) / 100
            roll_w = c3.selectbox("Rolling-return window (years)", [1, 3, 5], index=1)
            if names:
                cw = fa.category_warning(meta, names)
                if cw:
                    st.warning(cw)
                table = fa.compare_funds({n: navs[n] for n in names}, bench, years, rf, meta)
                if not table["Full window?"].all():
                    st.warning("Some funds do not have a full history for this window; their metrics are not like-for-like.")
                fmt = {"CAGR": "{:.1%}", "Volatility": "{:.1%}", "Sharpe": "{:.2f}", "Max drawdown": "{:.1%}",
                       "Beta": "{:.2f}", "Expense ratio": "{:.2%}", "Top-10 holdings %": "{:.0%}"}
                show_compact(table, fmt, ["CAGR", "Volatility", "Sharpe", "Max drawdown", "Expense ratio", "Full window?"], label="metrics")
                st.caption("Beta needs a benchmark; expense ratio and concentration come from factsheets. "
                           "No single metric (Sharpe or recent return) is a complete fund assessment.")
                wins = {n: fa.slice_period(navs[n], years) for n in names}
                growth = go.Figure()
                for n, s in wins.items():
                    growth.add_scatter(x=s.index, y=s / s.iloc[0] * 100, name=n)
                growth.update_layout(title="Growth of 100", height=340, margin=dict(t=40))
                st.plotly_chart(growth, theme=None, width="stretch")
                r1, r2 = st.columns(2)
                with r1:
                    dd = go.Figure()
                    for n, s in wins.items():
                        d = fa.drawdown_series(s)
                        dd.add_scatter(x=d.index, y=d, name=n)
                    dd.update_layout(title="Drawdown", yaxis_tickformat=".0%", height=320, margin=dict(t=40))
                    st.plotly_chart(dd, theme=None, width="stretch")
                with r2:
                    rr = go.Figure()
                    for n in names:
                        s = fa.rolling_returns(navs[n], roll_w)
                        if len(s):
                            rr.add_scatter(x=s.index, y=s, name=n)
                    rr.update_layout(title=f"{roll_w}Y rolling returns (annualised)", yaxis_tickformat=".0%", height=320, margin=dict(t=40))
                    st.plotly_chart(rr, theme=None, width="stretch")
                st.session_state["fund_table"] = table
                st.session_state["data_note"] = data_note
                st.session_state["export_navs"] = {n: navs[n] for n in names}
                st.session_state["export_years"] = years
                st.session_state["export_roll"] = roll_w


    if PAGE == P_RESEARCH:
        if view == "Sectors & dry periods":
            st.subheader("Sectors & dry periods")
            st.caption("A 'dry period' is a stretch with no progress: the wait to regain a previous high, a run of negative or below-inflation "
                       "returns, or lagging the broad market. Sectors are measured through proxies (sector index funds or ETFs). "
                       "History describes the past; it does not forecast the future.")
            s_navs, s_bench, s_meta, s_note = pick_data("sec", "sector")
            dq_panel("sec", s_navs, s_meta, s_note)
            if len(s_navs) >= 1:
                infl = st.number_input("Inflation for 'below inflation' test %", 0.0, 15.0, 6.0, 0.5, key="sec_infl") / 100
                if risk is not None:
                    horizon = float(risk.liquidity_horizon)
                    tol_dd = TOLERABLE_DECLINE[inputs.answers["tolerable_decline"]]
                    st.caption(f"Using your questionnaire: horizon {horizon:g} years, tolerable decline about {tol_dd:.0%}.")
                else:
                    c1, c2 = st.columns(2)
                    horizon = float(c1.number_input("Your investment horizon (years)", 1, 40, 5, key="sec_h"))
                    tol_dd = c2.slider("Temporary fall you could tolerate %", 5, 60, 20, key="sec_t") / 100
                summ = sa.sector_summary(s_navs, s_bench, infl)
                pct = ["CAGR", "Volatility", "Max drawdown", "% time >10% below peak", "Current drawdown", "% 1Y windows negative",
                       "% 3Y windows below inflation", "Worst year", "Best year", "% 1Y windows lagging benchmark"]
                fmt = {c: "{:.1%}" for c in pct}
                fmt.update({"History (yrs)": "{:.1f}", "Longest underwater (yrs)": "{:.1f}", "Years since high": "{:.1f}",
                            "Longest negative-1Y spell (yrs)": "{:.1f}", "Longest lag vs benchmark (yrs)": "{:.1f}"})
                st.markdown("**Dry-period scorecard**")
                show_compact(summ, fmt, ["CAGR", "Volatility", "Max drawdown", "Current drawdown", "Longest underwater (yrs)", "History (yrs)"], label="dry-period measures")
                st.caption("Dry-period risk: High if the longest wait for a new high exceeded 5 years or the series spent over 50% of days more than 10% "
                           "below a prior peak; Moderate at 3 years / 30%. Trend is context only.")
                warns = sa.horizon_warnings(summ, horizon, tol_dd)
                if warns:
                    with st.expander(f"Compared with your horizon and tolerance ({len(warns)} notes)", expanded=True):
                        for w in warns:
                            st.write("• " + w)

                st.markdown("**Underwater episodes (falls of 10% or more)**")
                rows = []
                for n, s in s_navs.items():
                    ep = dp.drawdown_episodes(s, 0.10)
                    for _, r in ep.iterrows():
                        rows.append({"Sector": n, "Start": r["peak_date"], "Finish": r["recovery_date"] if pd.notna(r["recovery_date"]) else s.index[-1],
                                     "Depth": f"{r['depth']:.0%}", "Status": "Still below peak" if r["ongoing"] else "Recovered"})
                if rows:
                    tl = px.timeline(pd.DataFrame(rows), x_start="Start", x_end="Finish", y="Sector", color="Status", hover_data=["Depth"],
                                     color_discrete_map={"Recovered": theme.TEAL_LIGHT, "Still below peak": theme.RED})
                    tl.update_layout(height=120 + 40 * len(s_navs), margin=dict(t=20))
                    st.plotly_chart(tl, theme=None, width="stretch")
                else:
                    st.info("No falls of 10% or more in this history.")

                cal = dp.calendar_returns(s_navs)
                if not cal.empty:
                    h1, h2 = st.columns(2)
                    with h1:
                        hm = px.imshow(cal.T, text_auto=".0%", color_continuous_scale="RdYlGn", color_continuous_midpoint=0, aspect="auto",
                                       title="Calendar-year returns (latest year is year-to-date)")
                        hm.update_layout(height=120 + 45 * len(cal.columns), margin=dict(t=40), coloraxis_showscale=False)
                        st.plotly_chart(hm, theme=None, width="stretch")
                    with h2:
                        rk = sa.rotation_ranks(s_navs).astype(float)
                        rm = px.imshow(rk.T, text_auto=".0f", color_continuous_scale="RdYlGn_r", aspect="auto",
                                       title="Rotation: rank each year (1 = best)")
                        rm.update_layout(height=120 + 45 * len(cal.columns), margin=dict(t=40), coloraxis_showscale=False)
                        st.plotly_chart(rm, theme=None, width="stretch")
                    st.dataframe(sa.rotation_summary(s_navs), width="stretch")
                cm = sa.correlation_matrix(s_navs)
                if not cm.empty:
                    with st.expander("Diversification: correlation of daily returns"):
                        st.plotly_chart(px.imshow(cm, text_auto=".2f", zmin=-1, zmax=1, color_continuous_scale="RdBu_r"), theme=None, width="stretch")
                        st.caption("High correlation means sectors tend to be dry at the same time, so holding both diversifies less.")

                st.markdown("**Single-sector detail**")
                pick = st.selectbox("Sector", list(s_navs), key="sec_detail_pick")
                sel = s_navs[pick]
                win = st.selectbox("Rolling window (years)", [1, 3, 5], index=1, key="sec_win")
                sp = dp.dry_spells(sel, win, infl)
                rr = fa.rolling_returns(sel, win)
                fig = go.Figure()
                if len(rr):
                    fig.add_scatter(x=rr.index, y=rr, name=f"{win}Y rolling return")
                    fig.add_hline(y=0, line_dash="dash")
                    fig.add_hline(y=infl, line_dash="dot", annotation_text="inflation")
                    for _, r in sp.iterrows():
                        fig.add_vrect(x0=r["start"], x1=r["end"], fillcolor="red", opacity=0.12, line_width=0)
                fig.update_layout(title=f"{pick}: {win}Y rolling return; shaded = below inflation", yaxis_tickformat=".0%", height=320, margin=dict(t=40))
                st.plotly_chart(fig, theme=None, width="stretch")
                dd = fa.drawdown_series(sel)
                dfig = go.Figure(go.Scatter(x=dd.index, y=dd, fill="tozeroy", line_color=theme.RED))
                dfig.update_layout(title="Drawdown from previous high", yaxis_tickformat=".0%", height=260, margin=dict(t=40))
                st.plotly_chart(dfig, theme=None, width="stretch")
                with st.expander("Technical trend (context only, not scored)"):
                    st.dataframe(tech.trend_table(s_navs).style.format(
                        {"RSI(14)": "{:.0f}", "3M": "{:.1%}", "6M": "{:.1%}", "12M": "{:.1%}", "12-1M momentum": "{:.1%}", "vs 52w high": "{:.1%}"}, na_rep="n/a"),
                        width="stretch")
                    st.caption("Moving averages and RSI describe the current trend only; they do not predict returns and are weak tools for choosing long-term funds.")
                with st.expander("Search terms for sector proxies (live mode)"):
                    st.dataframe(pd.DataFrame({"Sector": list(sa.SECTOR_PROXY_SEARCH), "Search term": list(sa.SECTOR_PROXY_SEARCH.values())}),
                                 width="stretch", hide_index=True)
                    st.caption("Availability varies; verify each result is the intended index and plan type.")
                st.session_state["extra_sections"] = [sector_section(summ, warns, s_note)]
                st.session_state["extra_files"] = {"sector_summary.csv": summ.reset_index(), "sector_calendar_returns.csv": cal.reset_index(names="year")}
            else:
                st.info("Load sector proxies to see dry periods.")

    if PAGE == P_RESEARCH:
        if view == "Fund scorecard":
            st.subheader("Fund scorecard (compare within one category)")
            st.caption("Market metrics come from NAV history; fundamentals (expense, P/E, ROE, tenure...) come from factsheets you enter, because NAV data "
                       "does not contain them. Scores are percentile ranks among the funds you compare: a research aid, not a recommendation.")
            f_navs, f_bench, f_meta, f_note = pick_data("sc", "fund")
            for key in ("extra_sections_el", "extra_sections_sc", "extra_files_sc", "score_context"):
                st.session_state.pop(key, None)
            sc_issues = dq_panel("sc", f_navs, f_meta, f_note)
            if len(f_navs) >= 2:
                cats = sorted({f_meta.get(n, {}).get("category", "") for n in f_navs} - {""})
                first = next(iter(f_navs))
                same = [n for n in f_navs if f_meta.get(n, {}).get("category") == f_meta.get(first, {}).get("category")] if cats else list(f_navs)
                chosen = st.multiselect("Funds to score (same category and plan type)", list(f_navs), default=same if len(same) >= 2 else list(f_navs)[:3], key="sc_funds")
                cw = fa.category_warning(f_meta, chosen) if chosen else None
                if cw:
                    st.warning(cw)
                if len(chosen) >= 2:
                    fs = pd.DataFrame({"fund": chosen, "category": [f_meta.get(n, {}).get("category", "") for n in chosen]})
                    for c in sc.FACTSHEET_COLUMNS[2:]:
                        fs[c] = float("nan")
                    for n in chosen:
                        m = f_meta.get(n, {})
                        fs.loc[fs["fund"] == n, "expense_ratio"] = m.get("expense_ratio", float("nan"))
                        fs.loc[fs["fund"] == n, "top10_concentration"] = m.get("top10_concentration", float("nan"))
                    st.markdown("**Factsheet inputs** (edit cells, or upload a CSV). Fractions: 0.0070 = 0.70%.")
                    st.download_button("Download factsheet CSV template", sc.FACTSHEET_TEMPLATE, file_name="factsheet_template.csv", mime="text/csv")
                    up = st.file_uploader("Upload factsheet CSV (optional)", type="csv", key="sc_fs_up")
                    if up is not None:
                        try:
                            fs = sc.parse_factsheet_csv(up)
                        except Exception as e:
                            st.error(f"Could not read factsheet: {e}")
                    show_cols = sc.FACTSHEET_COLUMNS
                    for c in show_cols:
                        if c not in fs.columns:
                            fs[c] = float("nan")
                    fs = fs[show_cols].drop_duplicates("fund").set_index("fund").reindex(chosen).rename_axis("fund").reset_index()
                    fs["category"] = fs["category"].fillna("").astype(str)
                    st.caption("For CSVs, enter the specific category, such as Large Cap, Short Duration Debt or Nifty 50 Index. Live categories take precedence.")
                    fs = st.data_editor(fs, width="stretch", hide_index=True, key=f"sc_edit_{len(chosen)}_{'|'.join(chosen)[:60]}")
                    c1, c2 = st.columns(2)
                    infl2 = c1.number_input("Inflation %", 0.0, 15.0, 6.0, 0.5, key="sc_infl") / 100
                    rf2 = c2.number_input("Risk-free rate %", 0.0, 15.0, fa.DEFAULT_RF * 100, 0.25, key="sc_rf") / 100
                    mode = st.radio("Ranking strategy", ["Investor profile", "Manual research"], horizontal=True,
                                    index=0 if risk is not None else 1, key="ranking_mode")
                    if mode == "Investor profile":
                        profile_scorecard({n: f_navs[n] for n in chosen}, fs, f_bench, f_meta, infl2, rf2, sc_issues, f_note)
                    else:
                        st.caption("Manual research ignores investor fit and uses your own weights.")
                        st.markdown("**Theme weights**")
                        w1, w2, w3, w4 = st.columns(4)
                        wts = {"returns": w1.slider("Return consistency", 0, 100, 30, 5, key="w_r"), "risk": w2.slider("Risk & dry periods", 0, 100, 30, 5, key="w_k"),
                               "cost": w3.slider("Cost & structure", 0, 100, 20, 5, key="w_c"), "quality": w4.slider("Portfolio quality", 0, 100, 20, 5, key="w_q")}
                        if sum(wts.values()) == 0:
                            st.error("At least one theme weight must be above zero.")
                        else:
                            sub = {n: f_navs[n] for n in chosen}
                            table = sc.build_table(sub, fs, f_bench, infl2, rf2)
                            scores = sc.score_funds(table, {k: v / 100 for k, v in wts.items()})
                            show_compact(scores, {c: "{:.0f}" for c in scores.columns if c not in ("Data coverage", "Rank")} | {"Data coverage": "{:.0%}", "Rank": "{:.0f}"},
                                         ["Rank", "Total score", "Overall", "Data coverage"] + list(scores.columns[:2]), label="theme scores")
                            st.caption("Themes missing data are left out and the remaining weights are rescaled; check 'Data coverage'. With few funds, ranks swing widely.")
                            fl = sc.flags(table)
                            if fl:
                                with st.expander("Caveats per fund", expanded=True):
                                    for k, v in fl.items():
                                        st.write(f"• **{k}**: " + "; ".join(v))
                            st.dataframe(sc.trend_context(sub).to_frame(), width="stretch")
                            with st.expander("Raw metrics behind the scores"):
                                labels = {k: v[2] for k, v in sc.METRICS.items()}
                                st.dataframe(table[list(sc.METRICS)].rename(columns=labels), width="stretch")
                            st.session_state["extra_sections_sc"] = [scorecard_section(scores, fl, f_note)]
                            st.session_state["extra_files_sc"] = {"fund_scorecard.csv": scores.reset_index(), "fund_scorecard_raw.csv": table.reset_index()}

            else:
                st.info("Load at least two funds to score them.")

    if PAGE == P_RESEARCH:
        if view == "Data quality":
            st.subheader("Data quality and provenance")
            st.caption("Automatic checks run each time you load series on the comparison, sector or scorecard tabs: gaps, stale NAVs, jumps, duplicates, short history, mixed plans or options.")
            shown = False
            for pref, label in (("fund", "Fund comparison"), ("sec", "Sectors"), ("sc", "Fund scorecard")):
                if f"dq_{pref}" in st.session_state:
                    shown = True
                    tbl, prov = st.session_state[f"dq_{pref}"]
                    st.markdown(f"**{label}**: source {prov['source']} · latest NAV {prov['as_of']} · retrieved {prov['retrieved_at']}")
                    st.caption(DATA_KINDS[prov.get("kind", "real")][0] + ": " + DATA_KINDS[prov.get("kind", "real")][1])
                    if len(tbl):
                        st.dataframe(tbl, hide_index=True, width="stretch")
                    elif prov.get("kind") == "synthetic":
                        st.info("No problems flagged. Synthetic data: this says nothing about real investment data.")
                    else:
                        st.info("Automatic checks flagged nothing. They test format, gaps and staleness only; they do not verify accuracy.")
            if not shown:
                st.info("Load some funds on another tab first.")

elif PAGE in (P_PORT, P_MON):
    if PAGE == P_PORT:
        header("Portfolio Builder", "Illustrative planning tools. Returns are assumptions.")
        choices = ['Portfolio builder', 'Focused picks', 'Goal & allocation', 'Crash scenarios', 'Overlap & concentration', 'Debt stress']
        view = st.selectbox("Portfolio tool", choices, key="portfolio_view")
    else:
        header("Monitoring", "Review calendar, drift, goal progress and alerts. Alerts are prompts to review, not trading instructions.")
        if risk is not None:
            st.info(f"Next review suggested: **{risk.next_review:%d %b %Y}** ({risk.review_months} months)" + (": " + "; ".join(risk.review_reasons) if risk.review_reasons else "."))
    if PAGE == P_PORT:
        if view == "Focused picks":
            body_focused()
    if PAGE == P_PORT:
        if view == "Goal & allocation":
            if risk is None:
                need_assessment('goal')
            else:
                lo, hi = alloc_mod.EQUITY_BANDS[risk.profile]
                st.subheader("Illustrative allocation")
                st.caption(f"Equity band for {risk.profile}: {lo:.0%}-{hi:.0%}. The shorter of your time-to-withdrawal and goal horizon "
                           f"({risk.liquidity_horizon:g} years) may cap equity further. Illustrative allocation.")
                tilt = st.slider("Position within the profile's equity band", 0.0, 1.0, 0.5, 0.05, help="0 = lowest equity, 1 = highest in band", key="tilt_v")
                with st.expander("Return and volatility assumptions (illustrative, editable)"):
                    assumptions = {}
                    cols = st.columns(3)
                    for col, k in zip(cols, ("equity", "debt", "cash")):
                        d = alloc_mod.DEFAULT_ASSUMPTIONS[k]
                        assumptions[k] = {
                            "return": col.number_input(f"{k.title()} return %", value=d["return"] * 100, step=0.5, key=f"r_{k}") / 100,
                            "vol": col.number_input(f"{k.title()} volatility %", value=d["vol"] * 100, step=0.5, key=f"v_{k}") / 100}
                alloc = alloc_mod.allocation_for(risk.profile, risk.liquidity_horizon, tilt)
                ret, vol = alloc_mod.portfolio_stats(alloc, assumptions)
                feas = assess_goal(risk, alloc, assumptions, a["shortfall_preference"])

                g1, g2 = st.columns(2)
                with g1:
                    pie = px.pie(names=["Equity", "Debt", "Cash"], values=[alloc.equity, alloc.debt, alloc.cash], hole=0.5,
                                 color_discrete_sequence=[theme.TEAL, theme.TEAL_LIGHT, theme.SKY])
                    pie.update_layout(height=300, margin=dict(t=10, b=10))
                    st.plotly_chart(pie, theme=None, width="stretch")
                    st.metric("Assumed portfolio return (annual)", f"{ret:.1%}")
                    st.metric("Assumed portfolio volatility", f"{vol:.1%}")
                with g2:
                    st.markdown("#### Goal feasibility")
                    st.metric("Goal feasibility", feas.label, delta="base case reaches target" if feas.feasible else f"shortfall ₹{feas.shortfall:,.0f}",
                              delta_color="normal" if feas.feasible else "inverse")
                    st.write(f"Target ₹{goal.goal_amount:,.0f} today" + (f" → **₹{feas.target:,.0f}** in {goal.horizon_years:g} years at "
                             f"{goal.inflation_rate:.1%} inflation" if goal.inflation_linked else " (fixed)"))
                    bar = go.Figure(go.Bar(x=["Pessimistic", "Base", "Optimistic"], y=[feas.pessimistic_value, feas.base_value, feas.optimistic_value],
                                           marker_color=[theme.SKY, theme.TEAL, theme.TEAL_LIGHT]))
                    bar.add_hline(y=feas.target, line_dash="dash", annotation_text="Target")
                    bar.update_layout(height=280, yaxis_title="Value at goal date (₹)", margin=dict(t=20))
                    st.plotly_chart(bar, theme=None, width="stretch")
                    st.caption("Scenarios shift the assumed return by one portfolio volatility. They are not forecasts.")
                if risk.required_return is not None:
                    st.write(f"Return needed to reach the goal: **{risk.required_return:.1%} a year** vs {ret:.1%} assumed for this portfolio.")
                else:
                    st.error("The goal needs more than 20% a year, which is not a realistic planning assumption.")
                if feas.levers:
                    st.markdown("**Alternatives if the plan falls short (your preferred option first; none is guaranteed):**")
                    for l in feas.levers:
                        st.write("• " + l)

    if PAGE == P_PORT:
        if view == "Crash scenarios":
            if risk is None:
                need_assessment('crash')
            else:
                st.subheader("Hypothetical downside scenarios")
                st.caption("A scenario, not a forecast or a maximum-loss estimate. Debt and cash can also lose value in stress.")
                s1, s2, s3 = st.columns(3)
                pf_value = s1.number_input("Portfolio value today (₹)", min_value=1_000, value=max(int(goal.current_investments), 100_000), step=10_000, key="cr_pf")
                eq_shock = s2.slider("Equity fall %", 5, 60, 20) / 100
                debt_shock = s3.slider("Debt fall %", 0, 10, 0) / 100
                res = crash_mod.simulate_crash(pf_value, alloc, eq_shock, debt_shock)
                x1, x2, x3 = st.columns(3)
                x1.metric("Value after fall", f"₹{res.end_value:,.0f}", f"-{res.loss_pct:.1%}", delta_color="inverse")
                x2.metric("Loss", f"₹{res.loss_amount:,.0f}")
                x3.metric("Approx. recovery", f"{res.recovery_years:.1f} yrs" if res.recovery_years is not None else "n/a",
                          help="At the assumed return, with no new money")
                tol_dec = TOLERABLE_DECLINE[a["tolerable_decline"]]
                warn = crash_mod.comfort_warning(res.loss_pct, tol_dec)
                if warn:
                    st.warning(warn)
                crashes = crash_mod.crash_table(pf_value, alloc, debt_shock=debt_shock)
                cb = go.Figure(go.Bar(x=[f"-{c.equity_shock:.0%} equity" for c in crashes], y=[c.end_value for c in crashes], marker_color=theme.TEAL))
                cb.add_hline(y=pf_value, line_dash="dash", annotation_text="Starting value")
                cb.update_layout(height=280, yaxis_title="Portfolio value (₹)", margin=dict(t=20))
                st.plotly_chart(cb, theme=None, width="stretch")

                st.markdown("#### Estimated impact on your goal")
                timing = {"Right now": 0.0, "Half-way to the goal": goal.horizon_years / 2, "One year before the goal date": max(goal.horizon_years - 1, 0.0)}
                impacts = [crash_mod.goal_impact(goal.current_investments, goal.monthly_contribution, goal.horizon_years, alloc, eq_shock,
                                                 t, feas.target, assumptions, debt_shock) for t in timing.values()]
                gi = pd.DataFrame([{"Shock timing": k, "Value at goal date (no shock)": f"₹{i.value_no_shock:,.0f}",
                                    "Value at goal date (with shock)": f"₹{i.value_with_shock:,.0f}", "Value lost": f"₹{i.value_lost:,.0f}",
                                    "Goal still met?": "Yes" if i.met_with_shock else f"No (short by ₹{i.shortfall_with_shock:,.0f})"}
                                   for k, i in zip(timing, impacts)])
                st.dataframe(gi, width="stretch", hide_index=True)
                st.caption("A late shock leaves little time to recover, which is why near-term goals suit lower equity exposure.")

    if PAGE == P_PORT:
        if view == "Portfolio builder":
            st.subheader("Investment amounts")
            st.caption("Returns can be negative. " + VERIFY_NOTE)
            c1, c2, c3 = st.columns(3)
            lump = c1.number_input("Lump sum to invest now (₹)", 0, 100_000_000, 500_000, 10_000, key="pb_lump")
            sip = c2.number_input("Monthly SIP (₹, optional)", 0, 10_000_000, 0, 1_000, key="pb_sip")
            pb_infl = c3.number_input("Inflation % (for today's-money values)", 0.0, 15.0, 6.0, 0.5, key="pb_infl") / 100
            if risk is not None:
                pb_profile = risk.profile
                pb_alloc = alloc_mod.allocation_for(risk.profile, risk.liquidity_horizon)
                st.caption(f"Mix for your {pb_profile} profile (investment horizon {risk.liquidity_horizon:g} years): equity {pb_alloc.equity:.0%} / "
                           f"debt {pb_alloc.debt:.0%} / cash {pb_alloc.cash:.0%}.")
            else:
                d1, d2 = st.columns(2)
                pb_profile = d1.selectbox("Risk profile (or complete the questionnaire to get yours)", list(PROFILES), index=2, key="pb_profile")
                pb_h = d2.number_input("Investment horizon (years)", 1, 40, 10, key="pb_h")
                pb_alloc = alloc_mod.allocation_for(pb_profile, float(pb_h))
                st.caption(f"Mix: equity {pb_alloc.equity:.0%} / debt {pb_alloc.debt:.0%} / cash {pb_alloc.cash:.0%}.")
            if lump + sip <= 0:
                st.info("Enter a lump sum and/or a monthly SIP.")
            else:
                hold = pb.holdings(pb_profile, pb_alloc, float(lump), float(sip))
                with st.expander("Assumed return and volatility per category (editable)"):
                    ed = hold[["key", "Category"]].copy()
                    ed["Expected return %"] = [pb.CATEGORY_ASSUMPTIONS[k][0] * 100 for k in ed["key"]]
                    ed["Volatility %"] = [pb.CATEGORY_ASSUMPTIONS[k][1] * 100 for k in ed["key"]]
                    ed = st.data_editor(ed.drop(columns=["key"]), hide_index=True, width="stretch", disabled=["Category"],
                                        key=f"pb_edit_{pb_profile}")
                    cat_a = {k: (float(r["Expected return %"]) / 100, max(float(r["Volatility %"]), 0.0) / 100)
                             for k, (_, r) in zip(hold["key"], ed.iterrows())}
                proj = pb.projection_table(hold, pb.HORIZONS, pb_infl, cat_a)
                tbl = hold[["Category", "Sleeve", "Weight", "Lump sum (₹)", "Monthly SIP (₹)"]].copy()
                st.markdown("**Where the money goes (fund categories to research)**")
                st.dataframe(tbl.style.format({"Weight": "{:.1%}", "Lump sum (₹)": "₹{:,.0f}", "Monthly SIP (₹)": "₹{:,.0f}"}), width="stretch", hide_index=True)
                with st.expander("Projected values by year"):
                    st.dataframe(proj.style.format({**{c: "₹{:,.0f}" for c in proj.columns if "(₹)" in c},
                                                    **{c: "{:.1%}" for c in proj.columns if c.startswith("Annual return")}}),
                                 width="stretch", hide_index=True)
                    st.caption("Low / high = a typical range (one standard deviation of the annualised return, which narrows with time), NOT a worst or best case. "
                               "Base value in today's money removes inflation. Before tax; no withdrawals or rebalancing. The 1-year row shows what this "
                               "same mix could do in one year; it is not a plan for money needed within a year.")
                st.caption("The chart shows a range of illustrative outcomes. Losses can exceed the low case.")
                fan = pb.fan(hold, 10, cat_a)
                fg = go.Figure()
                fg.add_scatter(x=fan["Year"], y=fan["High"], name="High case", line=dict(width=0))
                fg.add_scatter(x=fan["Year"], y=fan["Low"], name="Typical range", fill="tonexty", line=dict(width=0), fillcolor=theme.tint(0.18))
                fg.add_scatter(x=fan["Year"], y=fan["Base"], name="Base case", line=dict(color=theme.TEAL))
                fg.add_scatter(x=fan["Year"], y=fan["Invested"], name="Amount invested", line=dict(dash="dash", color="grey"))
                fg.update_layout(title="Projected value over 10 years", xaxis_title="Years", yaxis_title="₹", height=340, margin=dict(t=40))
                st.plotly_chart(fg, theme=None, width="stretch")
                if lump > 0:
                    stress = crash_mod.simulate_crash(float(lump), pb_alloc, 0.30, 0.0)
                    st.info(f"Stress check: if equity fell 30% soon after investing, a ₹{lump:,.0f} lump sum could drop to about ₹{stress.end_value:,.0f} "
                            f"({stress.loss_pct:.1%} loss). That is outside the 'typical range' above and has happened in past markets.")
                with st.expander("Value of each category by horizon (base case)"):
                    cp = pb.category_projection(hold, pb.HORIZONS, cat_a)
                    st.dataframe(cp.style.format({"Weight": "{:.1%}", "Assumed return": "{:.1%}", "Assumed volatility": "{:.1%}",
                                                  **{c: "₹{:,.0f}" for c in cp.columns if c.startswith(("Lump", "Monthly", "Base"))}}),
                                 width="stretch", hide_index=True)
                st.session_state["extra_sections_pb"] = [portfolio_section(pb_profile, hold, proj, float(lump), float(sip))]
                st.session_state["extra_files_pb"] = {"portfolio_holdings.csv": hold.drop(columns=["key"]), "portfolio_projection.csv": proj}


    if PAGE == P_PORT:
        if view == "Overlap & concentration":
            body_overlap()
    if PAGE == P_MON:
        if risk is None:
            need_assessment("mon")
        else:
            body_monitoring()
    if PAGE == P_PORT:
        if view == "Debt stress":
            body_debt()

elif PAGE == P_PROFILES:
    header("Saved assessments and profiles", "What is stored for this session, and how to remove it")
    conn = persistence.connect()
    sid = st.session_state["session_id"]
    shared_ok = os.environ.get("SHOW_ALL_RUNS") == "1"
    st.metric("Consent on record", "Yes" if persistence.has_consent(conn, sid) else "No")
    scope = st.radio("Show", ["This session", "All saved runs"], horizontal=True) if shared_ok else "This session"
    runs = persistence.load_runs(conn, sid if scope == "This session" else None)
    if runs.empty:
        st.info("No saved assessments yet. Save one from Reports > Report & export.")
    else:
        st.dataframe(runs, width="stretch", hide_index=True)
        trend = px.line(runs.sort_values("id"), x="created_at", y=["capacity", "tolerance", "required", "bearable"], markers=True, title="Scores across saved assessments")
        trend.update_layout(height=320, margin=dict(t=40), yaxis_range=[0, 100])
        st.plotly_chart(trend, theme=None, width="stretch")
    reps = persistence.list_reports(conn, sid)
    st.markdown("#### Saved reports")
    if reps.empty:
        st.caption("None yet.")
    else:
        st.dataframe(reps, hide_index=True, width="stretch")
        pick = st.selectbox("Open a saved report", reps["id"].tolist(), format_func=lambda i: f"#{i} · " + str(reps.loc[reps["id"] == i, "title"].iloc[0]), key="rep_pick")
        md_saved = persistence.get_report(conn, int(pick))
        if md_saved:
            c1, c2 = st.columns(2)
            if not PDF_AVAILABLE:
                c1.info("Install reportlab to enable PDF export.")
            else:
                c1.download_button("Download as PDF", markdown_to_pdf(md_saved), file_name=f"report_{pick}.pdf", mime="application/pdf", key="rep_pdf")
            c2.download_button("Download as Markdown", md_saved, file_name=f"report_{pick}.md", key="rep_md")
    st.markdown("#### Your data")
    st.caption("Only scores, the profile label, the report text and your consent are stored, under a random session id. No names or contact details.")
    st.checkbox("Yes, delete everything stored for this session", key="del_ok")
    if st.button("Delete my stored data", disabled=not st.session_state.get("del_ok"), key="del_btn"):
        persistence.delete_session(conn, sid)
        st.success("Deleted.")
        st.rerun()
    if shared_ok and st.button("Delete ALL saved runs (admin)", key="del_all"):
        persistence.delete_all(conn)
        st.rerun()
    conn.close()

elif PAGE == P_GUIDE:
    header("Guide & settings")
    t_m, t_d, t_s = st.tabs(["Methodology", "Disclosures & limits", "Appearance"])
    with t_m:
        st.markdown(f"**Methodology version {METHODOLOGY_VERSION}.** Overall risk = the lower of capacity and tolerance. The goal sets the *required* risk and never raises the profile. "
                    "Level cut-offs are 35 and 65; profile cut-offs 20, 40, 60, 80. Required return is solved from your goal, assets, contributions and horizon.")
        st.markdown("**Fund scoring models** (weights are illustrative and not validated):")
        for g_, m_ in fsc.MODELS.items():
            if g_ == "other":
                continue
            st.write(f"• **{g_.title()}**: " + "; ".join(f"{k} {v[0]:.0%}" for k, v in m_.items()))
        st.caption("Scores are percentile ranks inside a peer group; funds with under 60% data coverage get no score. Eligibility rules are separate from the rank.")
        st.markdown("See docs/METHODOLOGY.md in the repository for formulas, and docs/DRY_PERIODS.md for the dry-period definitions.")
    with t_d:
        for d_ in DISCLOSURES:
            st.write("• " + d_)
        st.markdown("**Limitations**")
        for l_ in LIMITATIONS:
            st.write("• " + l_)
        st.markdown("**Review triggers**")
        for r_ in REVIEW_TRIGGER_TEXT:
            st.write("• " + r_)
    with t_s:
        opts = {"Ocean glass (default)": "glass", "Luxury Investment Banking": "banking", "Noir & yellow": "noir", "Indigo night": "indigo", "Roadmap navy": "roadmap_dark", "Midnight blue": "midnight"}
        def change_palette():
            st.session_state["palette"] = opts[st.session_state["palette_choice"]]

        st.session_state.setdefault("palette_choice", next(
            (label for label, name in opts.items() if name == theme.NAME), next(iter(opts))))
        st.selectbox("Colour palette", list(opts), key="palette_choice", on_change=change_palette)
        st.caption("Your selection applies across this session. Ocean glass uses a blue backdrop and translucent panels.")
