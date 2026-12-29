import os
from pathlib import Path

import pandas as pd
import psycopg

SQL = Path(__file__).resolve().parents[1] / "sql"


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"])


def query(db, statement, params=()):
    cursor = db.execute(statement, params)
    return pd.DataFrame(cursor.fetchall(), columns=[col.name for col in cursor.description])


def decide(db, customer_id, decision):
    # One immutable choice per campaign slot, even across concurrent browser sessions.
    return db.execute("""
        INSERT INTO clean.decisions(customer_id, decision)
        SELECT s.customer_id, %s FROM clean.scores s
        JOIN clean.customers c ON c.id = s.customer_id
        WHERE s.customer_id = %s AND c.consent AND s.cohort = 'Review'
          AND s.rank BETWEEN 1 AND 100 AND s.expected_value > 0
        ON CONFLICT (customer_id) DO NOTHING
        RETURNING customer_id
    """, (decision, customer_id)).fetchone() is not None
