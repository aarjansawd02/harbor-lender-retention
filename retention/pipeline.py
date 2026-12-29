import json

import pandas as pd
from psycopg.types.json import Jsonb

from .data import AS_OF, HISTORY, TABLES, generate
from .db import SQL, connect, query


def copy_rows(db, table, rows):
    with db.cursor() as cursor, cursor.copy(f"COPY {table} FROM STDIN") as stream:
        for record in rows:
            stream.write_row(record)


def load(db):
    db.execute((SQL / "raw.sql").read_text())
    for table, rows in generate().items():
        copy_rows(db, f"raw.{table}", rows)
    db.execute((SQL / "clean.sql").read_text())
    counts = {}
    for table in TABLES:
        raw_count, unique_count = db.execute(
            f"SELECT count(*), count(DISTINCT id) FROM raw.{table}").fetchone()
        count, distinct = db.execute(
            f"SELECT count(*), count(DISTINCT id) FROM clean.{table}").fetchone()
        if distinct != count or count == 0:
            raise ValueError(f"Failed key check on {table}")
        counts[table] = dict(raw=raw_count, duplicates=raw_count-unique_count,
                             rejected=unique_count-count, clean=count)
    failures = query(db, (SQL / "checks.sql").read_text())
    if failures.to_numpy().any():
        raise ValueError(failures)
    return counts


def snapshot(db, cutoff, labeled=False):
    features = query(db, (SQL / "features.sql").read_text(), (cutoff,))
    if not labeled:
        return features
    if (AS_OF - cutoff).days < 180:
        raise ValueError("Incomplete follow-up")
    outcomes = query(db, (SQL / "labels.sql").read_text(), (cutoff,))
    return features.drop(columns="customer_value").merge(outcomes, on="customer_id", validate="1:1")


def run(db):
    db.execute("SELECT pg_advisory_xact_lock(172940)")
    if db.execute("SELECT to_regclass('clean.report')").fetchone()[0]:
        report = db.execute("SELECT summary FROM clean.report").fetchone()[0]
        if any("PR-AUC" not in entry for entry in report["test"].values()):
            from .model import evaluate
            history = query(db, "SELECT * FROM clean.history ORDER BY cutoff, customer_id")
            refreshed = evaluate(history)
            if refreshed["model"] != report["model"]:
                raise ValueError("Reproduced model selection differs from saved scores")
            report.update(refreshed)
            db.execute("UPDATE clean.report SET summary = %s", (Jsonb(report),))
            print("Recomputed historical metrics with separate PR-AUC and AP.")
        print("Existing campaign retained, including decisions.")
        return
    from .model import score, train
    counts = load(db)
    history = pd.concat([snapshot(db, date, True) for date in HISTORY], ignore_index=True)
    copy_rows(db, "clean.history", history.itertuples(index=False, name=None))
    model, report = train(history)
    report["counts"] = counts
    report["outcomes_before"] = AS_OF.isoformat()
    current = score(model, snapshot(db, AS_OF))
    copy_rows(db, "clean.scores", (
        (r.customer_id, r.product, r.risk, Jsonb(r.reasons), r.action, r.cost, r.expected_value,
         r.cohort, None if pd.isna(r.rank) else int(r.rank)) for r in current.itertuples()
    ))
    db.execute("INSERT INTO clean.report VALUES (%s)", (Jsonb(report),))
    print(json.dumps(report, indent=2))
    print(current.groupby("cohort").risk.agg(["size", "mean"]))


if __name__ == "__main__":
    with connect() as connection:
        run(connection)
