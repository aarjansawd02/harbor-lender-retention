from datetime import date, timedelta
from math import exp

import numpy as np
from faker import Faker

HISTORY = (date(2023, 1, 1), date(2023, 7, 1), date(2024, 1, 1), date(2024, 7, 1))
AS_OF = date(2025, 1, 1)
TABLES = ("customers", "loans", "payments", "complaints", "interactions")


def generate(size=5000, seed=42):
    """Generate an index loan per borrower, plus any subsequent replacement."""
    rng = np.random.default_rng(seed)
    fake = Faker("en_US")
    fake.seed_instance(seed)
    rows = {name: [] for name in TABLES}

    def days(low, high):
        return timedelta(days=int(rng.integers(low, high)))

    def event(table, owner, cutoff, value):
        records = rows[table]
        records.append((len(records) + 1, owner, cutoff - days(1, 91), value))

    for cid in range(1, size + 1):
        opened = HISTORY[0] - days(100, 900)
        branch = rng.choice(["East", "West", "Central", "North", "South"])
        rows["customers"].append((
            cid, fake.name(), None if cid % 100 == 0 else str(branch),
            opened - days(0, 500), bool(rng.random() < .78), int(rng.integers(500, 3501))
        ))
        product = str(rng.choice(["Auto", "Personal", "Home"], p=[.35, .4, .25]))
        apr = round(float(rng.uniform(4, 12)) + {"Home": 0, "Auto": 2, "Personal": 5}[product], 2)
        maturity = AS_OF + days(35, 1600)
        closed = None
        for cutoff in (*HISTORY, AS_OF):
            friction = rng.normal()
            complaints = int(rng.poisson(.26 * exp(.65 * friction)))
            contacts = int(rng.poisson(.7 + .4 * complaints))
            late = int(rng.binomial(3, 1 / (1 + exp(2 - .75 * friction))))
            for i in range(3):
                paid = cutoff - timedelta(days=15 + 30 * i)
                rows["payments"].append((len(rows["payments"]) + 1, cid, paid,
                                         int(rng.integers(1, 15)) if i < late else 0))
            for _ in range(complaints):
                event("complaints", cid, cutoff, str(rng.choice(["Fees", "Service", "Billing"])))
            for _ in range(contacts):
                event("interactions", cid, cutoff, str(rng.choice(["Call", "Email", "Branch"])))
            if cutoff == AS_OF:
                break
            logit = (-3.7 + 1.15 * min(complaints, 3) + .65 * late + .15 * (apr - 9)
                     + .45 * (contacts == 0) + .55 * (maturity - cutoff < timedelta(days=540)))
            if rng.random() < 1 / (1 + exp(-logit)):
                closed = cutoff + days(0, 90)
                if rng.random() < .17:
                    start = closed + days(1, 91)
                    rows["loans"].append((size + cid, cid, product, start, start + days(900, 1500),
                                          None, apr, False))
                break
        rows["loans"].append((cid, cid, product, opened, maturity, closed, apr, True))

    # Reproducible ingestion issues. All duplicate records are exact copies.
    for name in TABLES:
        rows[name].extend(rows[name][:10])
    rows["loans"].append((2 * size + 1, size + 1, "Auto", HISTORY[0], AS_OF, None, 8, True))
    rows["payments"].append((len(rows["payments"]) + 1, 1, date(2010, 1, 1), 0))
    rows["loans"].append((2 * size + 2, 1, "Home", AS_OF, HISTORY[0], None, 6, False))
    return rows
