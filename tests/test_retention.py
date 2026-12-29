from datetime import timedelta

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from retention.data import AS_OF, HISTORY
from retention.db import SQL, connect, decide, query
from retention.model import FEATURES, allocate, candidates, recommend, shap_values
from retention.pipeline import snapshot


@pytest.fixture
def db():
    with connect() as conn:
        with conn.transaction(force_rollback=True):
            yield conn


def test_clean_data(db):
    assert not query(db, (SQL / "checks.sql").read_text()).to_numpy().any()
    report = db.execute("SELECT summary FROM clean.report").fetchone()[0]
    for name, row in report["counts"].items():
        assert row["duplicates"] == 10
        assert row["rejected"] == {"loans": 2, "payments": 1}.get(name, 0)
        assert row["raw"] == row["duplicates"] + row["rejected"] + row["clean"]
    assert report["counts"]["customers"]["clean"] == 5000
    assert db.execute("SELECT count(*) FROM clean.customers WHERE branch='Unknown'").fetchone()[0] == 50


def test_cutoff_and_followup(db):
    day = HISTORY[0]
    original = snapshot(db, day)
    db.execute("INSERT INTO clean.complaints VALUES (-1,1,%s,'Service')", (day,))
    pd.testing.assert_frame_equal(snapshot(db, day), original)
    db.execute("UPDATE clean.complaints SET filed=%s WHERE id=-1", (day-timedelta(days=90),))
    assert snapshot(db, day).iloc[0].complaints == original.iloc[0].complaints + 1
    assert "churn" not in snapshot(db, AS_OF)
    with pytest.raises(ValueError):
        snapshot(db, AS_OF, True)


def test_same_day_closure_and_return_window(db):
    day = HISTORY[0]
    db.execute("UPDATE clean.loans SET closed=%s WHERE id=1", (day,))
    db.execute("UPDATE clean.loans SET opened=maturity-1 WHERE customer_id=1 AND NOT is_index")
    assert snapshot(db, day, True).iloc[0].churn == 1
    db.execute("INSERT INTO clean.loans VALUES (-1,1,'Auto',%s,%s,NULL,8,false)",
               (day + timedelta(days=90), AS_OF))
    assert snapshot(db, day, True).iloc[0].churn == 0
    db.execute("UPDATE clean.loans SET closed=%s WHERE id=1", (day + timedelta(days=90),))
    db.execute("UPDATE clean.loans SET opened=maturity-1 WHERE id=-1")
    assert snapshot(db, day, True).iloc[0].churn == 0


def test_campaign_and_approval_rules(db):
    scores = query(db, """SELECT s.*, c.consent, c.customer_value FROM clean.scores s
                         JOIN clean.customers c ON c.id=s.customer_id ORDER BY s.rank""")
    review = scores[scores.cohort == "Review"]
    control = scores[scores.cohort == "Control"]
    assert len(review) == 100 and len(control) == 25
    assert review.risk.is_monotonic_decreasing
    pool = pd.concat([review, control])
    assert pool.consent.all() and (pool.expected_value > 0).all()
    assert np.allclose(pool.risk * pool.customer_value * .2 - pool.cost, pool.expected_value)
    assert (scores.reasons.map(len) == 3).all()
    assert not decide(db, int(control.iloc[0].customer_id), "Approved")
    cid = int(review.iloc[0].customer_id)
    db.execute("DELETE FROM clean.decisions WHERE customer_id=%s", (cid,))
    db.execute("UPDATE clean.customers SET consent=false WHERE id=%s", (cid,))
    assert not decide(db, cid, "Approved")
    db.execute("UPDATE clean.customers SET consent=true WHERE id=%s", (cid,))
    assert decide(db, cid, "Approved")
    assert not decide(db, cid, "Skipped")


def test_small_pool():
    frame = pd.DataFrame(dict(customer_id=[1, 2, 3], consent=[False, True, True],
                              expected_value=[100, -2, 5], risk=[.9, .8, .4]))
    assert allocate(frame).cohort.tolist() == ["Outside queue", "Outside queue", "Review"]


@pytest.mark.parametrize("model", candidates().values())
def test_shap_reconstructs_score(model):
    x = pd.DataFrame(np.random.default_rng(4).normal(size=(100, len(FEATURES))), columns=FEATURES)
    model.fit(x, (x.apr > 0).astype(int))
    effects, baseline = shap_values(model, x)
    risk = 1 / (1 + np.exp(-baseline - effects.sum(axis=1)))
    assert np.allclose(model.predict_proba(x)[:, 1], risk, atol=1e-6)


def test_actions():
    row = pd.Series(dict(complaints=2, apr=13, late=1))
    reason = dict(key="complaints", impact=1, fact="Complaints in 90 days: 2")
    assert recommend(row, [reason]) == ("Support call", 12)
    assert recommend(row, [dict(key="apr", impact=1)]) == ("Rate review", 30)


def test_analysis_sql(db):
    cursor = db.execute((SQL / "analysis.sql").read_text())
    for i in range(10):
        assert cursor.fetchone()
        assert bool(cursor.nextset()) == (i < 9)


def test_dashboard():
    app = AppTest.from_file("dashboard.py", default_timeout=30).run()
    assert not app.exception
    app.button[1].click().run()
    assert not app.exception and app.text_input
    app.text_input[0].set_value("no-match-xyz").run()
    assert app.info
    app.button[2].click().run()
    assert not app.exception and app.selectbox
