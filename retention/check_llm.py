"""Live model check. A template response is a failure for this command."""
from .db import connect
from .wording import reword, verified_snapshot


def main():
    with connect() as db:
        cases = db.execute("""
            SELECT s.customer_id, s.reasons FROM clean.scores s
            JOIN clean.customers c ON c.id = s.customer_id
            WHERE s.cohort = 'Review' AND c.consent ORDER BY s.rank
        """).fetchall()
        if not cases:
            raise SystemExit("No eligible cases.")
        selected = [cases[0]]
        mixed = next((case for case in cases if any(r["impact"] < 0 for r in case[1])), None)
        if mixed and mixed != cases[0]:
            selected.append(mixed)
        inputs = [(verified_snapshot(db, cid, reasons), reasons) for cid, reasons in selected]
    for row, reasons in inputs:
        result = reword(row, reasons)
        if result.warning or not result.text:
            raise SystemExit(f"Live inference failed. {result.warning}")
        print(result.source, result.text)


if __name__ == "__main__":
    main()
