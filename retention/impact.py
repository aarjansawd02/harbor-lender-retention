"""Read-only campaign planning and export. No model or queue writes."""
from dataclasses import dataclass

import pandas as pd

BASE_RATE = .20


@dataclass(frozen=True)
class Estimate:
    count: int
    at_risk: float
    gross: float
    cost: float
    saved: float

    @property
    def net(self):
        return self.gross - self.cost

    @property
    def break_even(self):
        return self.cost / self.at_risk if self.at_risk else None


def estimate(rows, rate):
    if not 0 <= rate <= 1:
        raise ValueError("Success rate must be between zero and one")
    at_risk = float((rows.risk * rows.customer_value).sum())
    return Estimate(len(rows), at_risk, at_risk * rate, float(rows.cost.sum()),
                    float(rows.risk.sum()) * rate)


def approved_export(queue):
    # The caller supplies the live queue, which is already consent-filtered.
    allowed = queue[(queue.status == "Approved") & (queue.cohort == "Review")
                    & queue.consent & (queue.expected_value > 0)]
    fields = ["rank", "customer_id", "product", "action", "cost", "decided_at"]
    out = allowed.sort_values("rank")[fields].copy()
    out["decided_at"] = pd.to_datetime(out.decided_at, utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return out.to_csv(index=False).encode("utf-8")
