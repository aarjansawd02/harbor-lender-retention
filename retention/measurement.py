"""Intent-to-treat evaluation using the same churn definition as model training."""
from datetime import date, timedelta
from math import sqrt

from .data import AS_OF
from .db import SQL

READY = AS_OF + timedelta(days=180)


def _interval(losses, size):
    """Wilson score limits for one proportion."""
    z = 1.95996398454
    p = losses / size
    denom = 1 + z*z/size
    center = (p + z*z/(2*size)) / denom
    width = z * sqrt(p * (1-p)/size + z*z/(4*size*size)) / denom
    return center - width, center + width


def compare_groups(db):
    """Use the first date missing from the outcome feed, never the wall clock."""
    saved = db.execute("SELECT summary->>'outcomes_before' FROM clean.report").fetchone()[0]
    data_before = date.fromisoformat(saved) if saved else AS_OF
    if data_before < READY:
        return None
    labels = (SQL / "labels.sql").read_text().strip().rstrip(";")
    rows = db.execute(f"""
        SELECT s.cohort, count(*), count(l.churn), sum(l.churn)
        FROM clean.scores s LEFT JOIN ({labels}) l USING (customer_id)
        WHERE s.cohort IN ('Control','Review')
        GROUP BY s.cohort
    """, (AS_OF,)).fetchall()
    # Include all original assignments, even if skipped or consent subsequently changed.
    if len(rows) != 2 or any(size != observed for _, size, observed, _ in rows):
        raise ValueError("Incomplete campaign outcomes")
    rates = {name: losses / size for name, size, _, losses in rows}
    limits = {name: _interval(losses, size) for name, size, _, losses in rows}
    control, review = rates["Control"], rates["Review"]
    difference = control - review
    # Newcombe interval for two independent proportions.
    low = difference - sqrt((control-limits["Control"][0])**2 + (limits["Review"][1]-review)**2)
    high = difference + sqrt((limits["Control"][1]-control)**2 + (review-limits["Review"][0])**2)
    return dict(control=control, review=review, difference=difference, low=low, high=high)
