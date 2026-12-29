from io import BytesIO

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from retention.impact import approved_export, estimate


def test_campaign_math_and_limits():
    rows = pd.DataFrame({"risk": [.4, .5], "customer_value": [2000, 1000], "cost": [12, 30]})
    plan = estimate(rows, .2)
    assert plan.count == 2
    assert plan.at_risk == 1300
    assert plan.saved == pytest.approx(.18)
    assert plan.net == 218
    assert estimate(rows, plan.break_even).net == pytest.approx(0)
    assert estimate(rows, 0).net == -42
    assert estimate(rows, 1).net == 1258
    assert estimate(rows.head(0), .2).break_even is None
    with pytest.raises(ValueError):
        estimate(rows, 1.1)


def test_export_excludes_unapproved_controls_and_withdrawals():
    rows = pd.DataFrame({
        "rank": [1, 2, 3, 4, 5], "customer_id": [11, 22, 33, 44, 55],
        "product": "Auto", "action": "Support call", "cost": 12,
        "decided_at": pd.Timestamp("2025-01-01", tz="UTC"), "expected_value": 100,
        "status": ["Approved", "Pending", "Skipped", "Approved", "Approved"],
        "cohort": ["Review"] * 4 + ["Control"], "consent": [True, True, True, False, True],
        "full_name": "Private name",
    })
    exported = pd.read_csv(BytesIO(approved_export(rows)))
    assert exported.customer_id.tolist() == [11]
    assert "full_name" not in exported
    assert exported.decided_at.tolist() == ["2025-01-01T00:00:00Z"]
    assert pd.read_csv(BytesIO(approved_export(rows.iloc[1:]))).empty


def test_planner_navigation():
    app = AppTest.from_file("dashboard.py", default_timeout=30).run()
    app.button[3].click().run()
    assert not app.exception and app.slider[0].value == 20
    app.slider[0].set_value(0).run()
    assert not app.exception
    app.selectbox[0].select("Approved only").run()
    assert not app.exception
    app.button[0].click().run()
    assert not app.exception and not app.slider
