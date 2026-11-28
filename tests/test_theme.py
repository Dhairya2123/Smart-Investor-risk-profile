from smart_investor import theme


def test_kpi_cards_escape_and_clamp():
    h = theme.kpi_cards_html([{"label": "<b>x</b>", "score": 150, "level": "High", "sub": "a & b"},
                              {"label": "Overall", "score": -5, "level": "Moderate", "hero": True}])
    assert "&lt;b&gt;" in h and "<b>x</b>" not in h and "a &amp; b" in h
    assert "width:100%" in h and "width:0%" in h and "si-card hero" in h


def test_hero_and_note_escape():
    assert "&lt;script&gt;" in theme.hero_html("<script>", "s", ["b"]) and "&amp;" in theme.note_html("a & b")


def test_template_registered_as_default():
    import plotly.io as pio
    theme.register_plotly_template()
    assert pio.templates.default == "si" and "si" in pio.templates


def test_css_defines_all_tokens():
    assert theme.TEAL in theme.CSS and "si-hero" in theme.CSS and "flex-wrap: wrap !important" in theme.CSS
