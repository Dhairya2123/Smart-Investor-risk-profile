"""Browse every published scheme without fetching history for the whole market."""
import pandas as pd
import streamlit as st

from . import amfi


@st.cache_data(ttl=600, show_spinner=False)
def current():
    try:
        return amfi.snapshot()
    except ValueError:
        return None, ""


def transfer(target, selections, page):
    st.session_state[target + "_store"] = selections
    st.session_state[target + "_pick"] = list(selections)
    st.session_state[target + "_src"] = "Live from mfapi.in"
    if target == "sc":
        st.session_state["research_view"] = "Fund scorecard"
    st.session_state["nav"] = page


def directory(get_catalog, shortlist, comparison, research):
    st.caption("Browse published NAVs. A listing does not establish that a scheme is open for new investments.")
    with st.expander("Data sources and report upload"):
        st.markdown(f"[AMFI Complete NAV Report]({amfi.REPORT_PAGE}) · [Historical NAV provider](https://www.mfapi.in/)")
        upload = st.file_uploader("Optional AMFI Complete NAV Report (.txt)", type="txt", key="amfi_up")
    if upload:
        try:
            df, source = amfi.parse_report(upload.getvalue()), "Uploaded report • unverified"
        except ValueError as exc:
            st.error(str(exc))
            return
    elif st.button("Refresh AMFI report", key="cta_refresh_amfi"):
        current.clear()
        try:
            df, source = amfi.snapshot(refresh=True)
        except ValueError:
            df, source = None, ""
    else:
        df, source = current()
    if df is None:
        st.warning("AMFI is unavailable. Trying the MFapi scheme list without latest NAVs.")
        df = get_catalog()
        if df is None or df.empty:
            st.info("No catalogue available. Upload the complete AMFI text file above or use Fund Comparison with historical NAV CSVs.")
            return
        source = "MFapi directory • AMC, category, plan and option inferred from name"
        df = df.assign(nav=float("nan"), date=pd.NaT, isin="", reinvestment_isin="")
    if source.startswith("Offline"):
        st.warning(source)
    else:
        st.caption(source)
    if df.date.notna().any():
        latest = df.date.max()
        st.caption(f"Newest NAV date {latest:%d %b %Y} · {df.nav.isna().sum():,} missing NAVs. Check each row for its own date.")
        if (pd.Timestamp.today().normalize() - latest).days > 5:
            st.warning("The newest reported NAV is over five days old.")
    st.caption("Plan and option may be inferred from scheme names. NAV changes exclude cash distributions.")
    full = len(df)
    if shortlist is not None:
        terms = dict(zip(shortlist["Category"], shortlist["Live search term"]))
        category = st.selectbox("Explore a category from your risk profile", ["All"] + list(terms))
        if category in terms:
            words = terms[category].replace(" direct growth", "").replace(" and ", " ").replace("midcap", "mid cap").replace("elss tax saver", "elss")
            st.caption(f"Keyword matches for {words}. Verify the reported category before comparing.")
            df = amfi.search(df, words)
    text = st.text_input("Search by scheme, fund house, code or ISIN", key="directory_q")
    with st.expander("Filter by fund house, category, plan or option"):
        filters = st.columns(2) + st.columns(2)
    for col, field, label in zip(filters, ["amc","category","plan","option"], ["Fund house","Category","Plan","Option"]):
        selected = col.selectbox(label, ["All"] + sorted(set(df[field]) - {""}), key="dir_" + field)
        if selected != "All":
            df = df[df[field] == selected]
    if text.strip() and not df.empty:
        df = amfi.search(df, text)
    st.write(f"**{len(df):,} of {full:,} scheme codes**")
    if df.empty:
        st.info("No matches. Clear a filter to broaden the search.")
        return
    view = df[["code","name","nav","date","amc","category","plan","option","isin","reinvestment_isin"]].copy()
    view["date"] = view.date.dt.strftime("%Y-%m-%d")
    view.columns = ["Code","Scheme","NAV (INR)","NAV date","Fund house","Category","Plan","Option","ISIN","Reinvestment ISIN"]
    detail = st.checkbox("Show all identifiers and plan details")
    st.dataframe(view if detail else view[["Fund house", "Scheme", "Code", "Plan", "Option", "NAV (INR)", "NAV date", "Category"]], hide_index=True, width="stretch", height=360)
    st.download_button("Download filtered directory", view.assign(Source=source).to_csv(index=False).encode("utf-8-sig"),
                       "fund_directory.csv", "text/csv", key="dl_directory")
    choices = {f"{r.name} ({r.code})": r.code for r in df.itertuples()}
    selected = st.multiselect("Choose schemes for historical analysis", list(choices), key="directory_selection")
    if selected:
        picks = {k: choices[k] for k in selected if k in choices}
        st.caption("History loads by scheme code from MFapi. Confirm the returned names and dates. This replaces the previous selection.")
        a,b = st.columns(2)
        a.button("Compare selected schemes", on_click=transfer, args=("fund", picks, comparison), type="primary")
        b.button("Open fund scorecard", on_click=transfer, args=("sc", picks, research))
