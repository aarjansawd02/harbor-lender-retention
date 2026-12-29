import base64
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from retention.data import AS_OF, HISTORY
from retention.db import connect, query
from retention.insights import findings, markdown
from retention.measurement import READY, compare_groups
from retention.model import metrics, recommend
from retention.pipeline import snapshot
from retention.publish import render_tour, tour_data
from retention.wording import choices


@pytest.fixture
def db():
    with connect() as conn, conn.transaction(force_rollback=True):
        yield conn


def test_ranking_and_areas():
    frame = pd.DataFrame({"churn": [1, 0, 1], "consent": True})
    result = metrics(frame, np.array([.9, .8, .7]))
    assert result["AP"] == pytest.approx(5/6)
    assert result["PR-AUC"] == pytest.approx(19/24)
    # After filtering by consent, losses rank first and 101st.
    frame = pd.DataFrame({"churn": [1, 1] + [0]*99 + [1], "consent": [False] + [True]*101})
    result = metrics(frame, np.linspace(1, 0, len(frame)))
    assert result["Precision@100"] == .01
    assert result["Recall@100"] == .5


def test_evaluation_windows_and_saved_results(db):
    dates = (*HISTORY, AS_OF)
    assert all((b-a).days >= 180 for a, b in zip(dates, dates[1:]))
    report = db.execute("SELECT summary FROM clean.report").fetchone()[0]
    assert report["model"] == max(report["validation_ap"], key=report["validation_ap"].get)
    for model in ("Logistic regression", "XGBoost"):
        assert set(report["test"][model]) == {"Precision@100", "Recall@100", "PR-AUC", "AP"}


def test_paid_and_contact_cutoff_excludes_future(db):
    cutoff = HISTORY[0]
    before = snapshot(db, cutoff)
    db.execute("INSERT INTO clean.payments VALUES(-1,1,%s,5)", (cutoff,))
    db.execute("INSERT INTO clean.interactions VALUES(-1,1,%s,'Call')", (cutoff+timedelta(days=1),))
    pd.testing.assert_frame_equal(snapshot(db, cutoff), before)


def test_all_reasons_and_actions_match_source(db):
    features = snapshot(db, AS_OF)
    scores = query(db, "SELECT customer_id, action, cost, reasons FROM clean.scores")
    joined = features.merge(scores, on="customer_id", validate="1:1")
    assert len(joined) == len(scores) == len(features)
    for row in joined.itertuples():
        assert choices(row, row.reasons)
        assert recommend(row, row.reasons) == (row.action, row.cost)
        magnitude = [abs(reason["impact"]) for reason in row.reasons]
        assert magnitude == sorted(magnitude, reverse=True)


def test_remaining_action_rules():
    row = pd.Series(dict(complaints=1, apr=12, late=1))
    reasons = [dict(key="complaints", impact=-1), dict(key="late", impact=.5)]
    assert recommend(row, reasons) == ("Payment check-in", 15)
    assert recommend(row, reasons[:1]) == ("Service check-in", 10)


def test_completed_and_incomplete_control_comparison(db):
    assert compare_groups(db) is None
    def set_coverage(day):
        db.execute("UPDATE clean.report SET summary=summary || jsonb_build_object('outcomes_before',%s::date)", (day,))
    set_coverage(READY-timedelta(days=1))
    assert compare_groups(db) is None
    # Simulated future data only in this rolled-back transaction.
    db.execute("""UPDATE clean.loans SET closed=%s WHERE is_index AND customer_id IN
                  (SELECT customer_id FROM clean.scores WHERE cohort='Control' ORDER BY customer_id LIMIT 5)""",
               (AS_OF,))
    cid = db.execute("SELECT customer_id FROM clean.scores WHERE rank=1").fetchone()[0]
    db.execute("UPDATE clean.loans SET closed=%s WHERE customer_id=%s AND is_index", (AS_OF, cid))
    db.execute("UPDATE clean.customers SET consent=false WHERE id=%s", (cid,))
    db.execute("""INSERT INTO clean.decisions(customer_id, decision) VALUES(%s, 'Skipped')
                  ON CONFLICT (customer_id) DO UPDATE SET decision='Skipped'""", (cid,))
    set_coverage(READY)
    result = compare_groups(db)
    assert result["review"] == .01 and result["control"] == .2
    assert result["difference"] == pytest.approx(.19)
    assert result["low"] < .19 < result["high"]


def test_reproducible_public_outputs(db):
    items = findings(db)
    assert len(items) == 10 and all(not item.table.empty for item in items)
    assert "10. How much" in markdown(items)
    html = render_tour(tour_data(db))
    assert "duration=120" in html and "__TOUR_DATA__" not in html
    assert "customer_id" not in html and "full_name" not in html
    encoded = html.split('src="data:audio/mpeg;base64,', 1)[1].split('"', 1)[0]
    recording = base64.b64decode(encoded, validate=True)
    assert recording and recording == Path("retention/tour.mp3").read_bytes()
    assert 'id="mute"' in html and 'id="caption"' in html


def test_history_and_walkthrough_ui():
    app = AppTest.from_file("dashboard.py", default_timeout=35).run()
    app.checkbox[0].check().run()
    assert not app.exception and len(app.get("iframe")) == 1
    assert len(app.selectbox[0].options) == 10
    app.selectbox[0].select(app.selectbox[0].options[-1]).run()
    assert not app.exception
