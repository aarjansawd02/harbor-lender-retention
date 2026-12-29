"""Build the offline walkthrough and readable SQL results from the demo database."""
import base64
import json
from pathlib import Path

from .db import connect, query
from .impact import BASE_RATE, estimate
from .insights import findings, markdown

ROOT = Path(__file__).resolve().parents[1]


def tour_data(db):
    queue = query(db, """
        SELECT s.rank, s.product, s.action, s.risk, s.reasons, s.cost, c.customer_value
        FROM clean.scores s JOIN clean.customers c ON s.customer_id=c.id
        WHERE s.cohort='Review' AND c.consent ORDER BY s.rank
    """)
    active, consented, control = db.execute("""
        SELECT count(*), count(*) FILTER(WHERE c.consent), count(*) FILTER(WHERE cohort='Control')
        FROM clean.scores s JOIN clean.customers c ON c.id=s.customer_id
    """).fetchone()
    report = db.execute("SELECT summary FROM clean.report").fetchone()[0]
    first = queue.iloc[0]
    plan = estimate(queue, BASE_RATE)
    return dict(
        active=active, consented=consented, control=control, selected=len(queue),
        population=report["counts"]["customers"]["clean"],
        precision=round(100*report["test"][report["model"]]["Precision@100"]),
        queue=[dict(rank=r.rank, product=r.product, risk=f"{r.risk:.1%}", action=r.action)
               for r in queue.head(4).itertuples()],
        reasons=[dict(fact=r["fact"], sign="Raises risk" if r["impact"]>0 else
                      "Lowers risk" if r["impact"]<0 else "Neutral") for r in first.reasons],
        cost=round(plan.cost), net=round(plan.net), gross=round(plan.gross),
        rate=round(BASE_RATE*100), half=round(estimate(queue, BASE_RATE/2).net),
    )


def render_tour(data):
    template = Path(__file__).with_name("tour.html").read_text(encoding="utf-8")
    # A data URL works in both Streamlit's inline frame and a downloaded file.
    narration = Path(__file__).with_name("tour.mp3").read_bytes()
    html = template.replace("__NARRATION__", base64.b64encode(narration).decode("ascii"))
    return html.replace("__TOUR_DATA__", json.dumps(data).replace("<", "\\u003c"))


def publish(db, folder):
    (folder / "docs").mkdir(exist_ok=True)
    (folder / "demo").mkdir(exist_ok=True)
    (folder / "docs" / "FINDINGS.md").write_text(markdown(findings(db)), encoding="utf-8")
    (folder / "demo" / "index.html").write_text(render_tour(tour_data(db)), encoding="utf-8")


if __name__ == "__main__":
    with connect() as connection:
        publish(connection, ROOT)
