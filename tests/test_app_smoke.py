"""Whole-app smoke test: every page renders, the wizard validates and keeps answers, and a full assessment flows through."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

from smart_investor.samples import PERSONAS_FULL

PAGES = ["Dashboard", "Risk Assessment", "Risk Profile", "Financial Health", "Fund Directory", "MF Research",
         "Fund Comparison", "Portfolio Builder", "Reports", "Monitoring", "Saved & Profiles", "Guide & Settings"]

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _app():
    return AppTest.from_file(APP, default_timeout=120).run()


def test_every_page_renders_without_an_assessment():
    at = _app()
    assert not at.exception
    for page in PAGES:
        at.session_state["nav"] = page
        at.run()
        assert not at.exception, (page, [e.value for e in at.exception])


def test_wizard_blocks_incomplete_step_and_keeps_answers():
    at = _app()
    at.session_state["nav"] = "Risk Assessment"
    at.run()
    [b for b in at.button if "Continue" in b.label][0].click().run()
    assert at.session_state["wiz_step"] == 1 and at.error
    for r in [*at.radio, *at.selectbox]:
        if r.key and r.key.startswith("q_") and r.value is None:
            r.set_value(r.options[0])
    at.run()
    for n in at.number_input:
        if n.key in ("q_net_worth", ) and n.value is None:
            n.set_value(1000.0)
    at.run()
    [b for b in at.button if "Continue" in b.label][0].click().run()
    [b for b in at.button if "Back" in b.label][0].click().run()
    assert sum(1 for r in [*at.radio, *at.selectbox] if r.key and r.key.startswith("q_") and r.value is not None) >= 3


def test_full_flow_after_loading_an_example():
    at = _app()
    for k, v in PERSONAS_FULL[next(iter(PERSONAS_FULL))].items():
        at.session_state[f"q_{k}"] = v
    at.session_state["nav"] = "Risk Assessment"
    at.session_state["q_goal_years"] = 10.0
    at.session_state["wiz_step"] = 5
    at.run()
    [b for b in at.button if "Calculate" in b.label][0].click().run()
    assert at.session_state["asmt_view"] == "results" and not at.exception
    assert "Risk Profile" in at.session_state["nav"]
    for page in PAGES:
        at.session_state["nav"] = page
        at.run()
        assert not at.exception, (page, [e.value for e in at.exception])


def test_switch_palette_and_restore_banking():
    at = _app()
    at.button(key="cta_group_Guide & Settings").click().run()
    for label, name in [("Noir & yellow", "noir"), ("Luxury Investment Banking (default)", "banking")]:
        at.selectbox(key="palette_choice").select(label).run()
        assert not at.exception
        assert at.session_state["palette"] == name
    at.button(key="cta_group_Dashboard").click().run()
    assert any('class="ib-cover"' in m.value for m in at.markdown)


def test_grouped_navigation_and_tool_views(monkeypatch):
    from smart_investor import scheme_catalog
    monkeypatch.setattr(scheme_catalog, "load_catalog", lambda *a, **kw: None)
    at = _app()
    assert len(at.sidebar.button) == 6
    at.button(key="cta_group_Risk Assessment").click().run()
    assert at.button(key="cta_page_Risk Profile")
    for key, value in next(iter(PERSONAS_FULL.values())).items():
        at.session_state[f"q_{key}"] = value
    at.session_state["q_goal_years"] = 10.0
    at.session_state["calculated"] = True
    for page, key in [("Reports", "report_view"), ("Portfolio Builder", "portfolio_view"), ("MF Research", "research_view")]:
        at.session_state["nav"] = page
        at.run()
        assert not at.exception
        for option in at.selectbox(key=key).options:
            at.selectbox(key=key).select(option).run()
            assert not at.exception, (option, [e.value for e in at.exception])
            if key == "research_view":
                visible = {r.key for r in at.radio}
                assert ("sec_src" in visible) == (option == "Sectors & dry periods")
                assert ("sc_src" in visible) == (option == "Fund scorecard")


def test_prefilled_profiles_and_restore():
    from smart_investor.samples import BRIEF_EXAMPLES
    from smart_investor.risk_engine import PROFILES
    at = _app()
    at.session_state["q_monthly_contribution"] = 4321.0
    at.session_state["investor_ref"] = "Original"
    for name, profile in zip(BRIEF_EXAMPLES, [*PROFILES, "Conservative"], strict=True):
        at.selectbox(key="example_choice").select(name).run()
        at.button(key="cta_load_example").click().run()
        assert not at.exception and at.session_state["nav"] == "Risk Profile"
        assert any(f">{profile}<" in m.value for m in at.markdown)
        at.button(key="res_edit").click().run()
        assert not at.exception and at.selectbox(key="q_income_stability").value == BRIEF_EXAMPLES[name]["income_stability"]
    at.button(key="cta_restore_own").click().run()
    assert not at.exception and "example_name" not in at.session_state
    assert at.session_state["q_monthly_contribution"] == 4321.0
    assert at.session_state["investor_ref"] == "Original"
    assert at.selectbox(key="q_income_stability").value is None
