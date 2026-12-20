"""Whole-app smoke test: every page renders, the wizard validates and keeps answers, and a full assessment flows through."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

from smart_investor.samples import PERSONAS_FULL

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _app():
    return AppTest.from_file(APP, default_timeout=120).run()


def test_every_page_renders_without_an_assessment():
    at = _app()
    assert not at.exception
    for page in at.sidebar.radio[0].options:
        at.session_state["nav"] = page
        at.run()
        assert not at.exception, (page, [e.value for e in at.exception])


def test_wizard_blocks_incomplete_step_and_keeps_answers():
    at = _app()
    at.session_state["nav"] = "Risk Assessment"
    at.run()
    [b for b in at.button if "Continue" in b.label][0].click().run()
    assert at.session_state["wiz_step"] == 1 and at.error
    for r in at.radio:
        if r.key and r.key.startswith("q_") and r.value is None:
            r.set_value(r.options[0])
    at.run()
    for n in at.number_input:
        if n.key in ("q_net_worth", ) and n.value is None:
            n.set_value(1000.0)
    at.run()
    [b for b in at.button if "Continue" in b.label][0].click().run()
    [b for b in at.button if "Back" in b.label][0].click().run()
    assert sum(1 for r in at.radio if r.value is not None) >= 3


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
    for page in at.sidebar.radio[0].options:
        at.session_state["nav"] = page
        at.run()
        assert not at.exception, (page, [e.value for e in at.exception])


def test_switch_palette_and_restore_banking():
    at = _app()
    at.sidebar.radio[0].set_value("Guide & Settings").run()
    for label, name in [("Noir & yellow", "noir"), ("Luxury Investment Banking (default)", "banking")]:
        at.selectbox(key="palette_choice").select(label).run()
        assert not at.exception
        assert at.session_state["palette"] == name
    at.sidebar.radio[0].set_value("Dashboard").run()
    assert any('class="ib-cover"' in m.value for m in at.markdown)
