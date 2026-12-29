"""Regression checks for the Streamlit review workspace."""
from datetime import date
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from smart_investor import data_loader, review, scheme_catalog


class ReviewTests(unittest.TestCase):
    def test_adjacent_years(self):
        nav = pd.Series([100, 125, 120, 96, 200],
                        index=pd.to_datetime(["2020-12-31", "2021-12-31", "2023-12-31",
                                              "2024-12-31", "2025-06-01"]))
        r = review.annual(nav, date(2025, 12, 31))
        self.assertEqual(len(r), 20)
        self.assertAlmostEqual(r.loc[2021], .25)
        self.assertAlmostEqual(r.loc[2024], -.2)
        self.assertEqual(r.count(), 2)
        self.assertTrue(pd.isna(review.trailing(nav, 5)))

    def test_review_navigation(self):
        app = AppTest.from_file("app.py", default_timeout=30).run()
        self.assertFalse(app.exception)
        app.button(key="cta_load_example").click().run()
        app.button(key="cta_review_IPS").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.get("download_button")), 2)
        app.session_state["nav"] = "Reports"
        app.session_state["report_view"] = "Investment Policy Statement"
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.get("download_button")), 2)
        app.session_state["cycle_mode"] = "Fictional demo"
        app.button(key="cta_review_Sectors").click().run()
        self.assertFalse(app.exception)
        choice = app.selectbox(key="cycle_name")
        choice.select(choice.options[-1]).run()
        app.button(key="cta_cycles").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="cycle_name").value, choice.options[-1])
        self.assertEqual(len(app.dataframe[0].value), 20)

    def test_scheme(self):
        name = "Test Fund Direct Growth"
        catalog = scheme_catalog.build_catalog([{"schemeCode": 123456, "schemeName": name}])
        nav = data_loader.synthetic_nav(name, .08, .12)
        meta = dict(name=name, fund_house="Test AMC", category="Equity", source="Fixture")
        with (
            patch.object(scheme_catalog, "load_catalog", return_value=catalog),
            patch.object(data_loader, "fetch_nav", return_value=(nav, meta)),
        ):
            app = AppTest.from_file("app.py", default_timeout=30).run()
            app.session_state["nav"] = "Fund Comparison"
            label = name + " (123456)"
            app.session_state["fund_pick"] = [label]
            app.session_state["fund_store"] = {label: 123456}
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(app.selectbox(key="review_scheme").value, label)
            self.assertEqual(len(app.table[0].value), 3)
