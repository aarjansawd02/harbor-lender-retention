"""Reproduce the portfolio figures from the seeded database.

These checks deliberately pin the published example. Revisit the report and
narrated tour if the data generator, scoring rules or campaign costs change.
"""
from retention.data import HISTORY
from retention.db import connect, query
from retention.model import CAPACITY, evaluate
from retention.publish import tour_data


def test_published_backtest():
    with connect() as db:
        history = query(db, "SELECT * FROM clean.history ORDER BY cutoff, customer_id")

    # Retrain from historical rows, independently of the saved clean.report.
    report = evaluate(history)
    pool = history.loc[(history.cutoff == HISTORY[-1]) & history.consent]
    assert (len(pool), pool.churn.sum()) == (2869, 239)
    assert report["model"] == "Logistic regression"

    for name, expected in {
        "Logistic regression": ("26.8%", "36.0%", "15.1%", "25.9%", "26.1%"),
        "XGBoost": ("25.8%", "37.0%", "15.5%", "24.2%", "24.4%"),
    }.items():
        result = report["test"][name]
        values = (report["validation_ap"][name], result["Precision@100"],
                  result["Recall@100"], result["PR-AUC"], result["AP"])
        row = tuple(f"{metric:.1%}" for metric in values)
        print(name, *row)
        assert row == expected

    precision = report["test"][report["model"]]["Precision@100"]
    lift = precision / pool.churn.mean()
    print(f"Top {CAPACITY}: {precision:.1%} vs {pool.churn.mean():.1%} overall, {lift:.1f}x lift")
    assert CAPACITY == 100 and round(lift, 1) == 4.3


def test_published_campaign():
    with connect() as db:
        demo = tour_data(db)
    assert (demo["population"], demo["active"], demo["consented"]) == (5000, 3313, 2582)
    assert (demo["selected"], demo["control"]) == (100, 25)
    assert (demo["rate"], demo["cost"], demo["half"], demo["net"]) == (20, 1254, 6235, 13724)
    print(f"Full queue: ${demo['cost']:,} cost, ${demo['half']:,} net at 10%, "
          f"${demo['net']:,} net at 20%")
