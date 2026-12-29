import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import auc, average_precision_score, precision_recall_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import DMatrix, XGBClassifier

from .impact import BASE_RATE
from .facts import FEATURES, facts

CAPACITY = 100
HOLDOUT = 25


def candidates():
    return {
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression()),
        "XGBoost": XGBClassifier(n_estimators=100, max_depth=3, learning_rate=.06,
                                 random_state=42, n_jobs=2),
    }


def metrics(frame, probabilities):
    pool = frame.loc[frame.consent, ["churn"]].assign(risk=probabilities[frame.consent])
    top = pool.nlargest(CAPACITY, "risk")
    precision, recall, _ = precision_recall_curve(pool.churn, pool.risk)
    return {
        "Precision@100": float(top.churn.mean()),
        "Recall@100": float(top.churn.sum() / max(1, pool.churn.sum())),
        "PR-AUC": float(auc(recall, precision)),
        "AP": float(average_precision_score(pool.churn, pool.risk)),
    }


def evaluate(history):
    # Use validation for selection. Reserve the most recent period for reporting.
    validation, test = sorted(history.cutoff.unique())[-2:]
    scores = {}
    for name, model in candidates().items():
        train_rows = history[history.cutoff < validation]
        valid = history[history.cutoff == validation]
        model.fit(train_rows[FEATURES], train_rows.churn)
        scores[name] = metrics(valid, model.predict_proba(valid[FEATURES])[:, 1])["AP"]
    winner = max(scores, key=scores.get)
    report = {"model": winner, "validation_ap": scores, "test": {}}
    for name, model in candidates().items():
        earlier = history[history.cutoff < test]
        later = history[history.cutoff == test]
        model.fit(earlier[FEATURES], earlier.churn)
        report["test"][name] = metrics(later, model.predict_proba(later[FEATURES])[:, 1])
    return report


def train(history):
    report = evaluate(history)
    final = candidates()[report["model"]].fit(history[FEATURES], history.churn)
    return final, report


def shap_values(model, features):
    """Exact additive contributions and base value on the log-odds scale."""
    if isinstance(model, XGBClassifier):
        values = model.get_booster().predict(DMatrix(features), pred_contribs=True)
        return values[:, :-1], values[:, -1]
    # Interventional linear SHAP with the training mean as the baseline.
    scaler, linear = model.steps[0][1], model.steps[1][1]
    return scaler.transform(features) * linear.coef_[0], np.full(len(features), linear.intercept_[0])


def explain(row, values):
    labels = facts(row)
    return [{"key": FEATURES[i], "fact": labels[FEATURES[i]], "impact": float(values[i])}
            for i in np.argsort(-np.abs(values))[:3]]


def recommend(row, reasons):
    drivers = {r["key"] for r in reasons if r["impact"] > 0}
    if "complaints" in drivers and row.complaints:
        return "Support call", 12
    if "apr" in drivers and row.apr >= 12:
        return "Rate review", 30
    if "late" in drivers and row.late:
        return "Payment check-in", 15
    return "Service check-in", 10


def allocate(frame):
    eligible = frame[frame.consent & (frame.expected_value > 0)]
    pool = eligible.sort_values(["risk", "customer_id"], ascending=[False, True]).head(CAPACITY + HOLDOUT)
    control = pool.sample(n=len(pool) // 5, random_state=42)
    review = pool.drop(control.index).head(CAPACITY)
    frame["cohort"] = "Outside queue"
    frame["rank"] = pd.Series(pd.NA, index=frame.index, dtype="Int64")
    frame.loc[control.index, "cohort"] = "Control"
    frame.loc[review.index, "cohort"] = "Review"
    frame.loc[review.index, "rank"] = np.arange(1, len(review) + 1)
    return frame


def score(model, frame):
    frame = frame.copy()
    frame["risk"] = model.predict_proba(frame[FEATURES])[:, 1].astype(float)
    shap, _ = shap_values(model, frame[FEATURES])
    frame["reasons"] = [explain(row, values) for row, values in zip(frame.itertuples(), shap)]
    frame["action"], frame["cost"] = zip(*(recommend(row, row.reasons) for row in frame.itertuples()))
    frame["expected_value"] = frame.risk * frame.customer_value * BASE_RATE - frame.cost
    return allocate(frame)
