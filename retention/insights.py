"""Build human-readable results directly from the ten PostgreSQL queries."""
import re
from dataclasses import dataclass

import pandas as pd

from .db import SQL


@dataclass
class Finding:
    question: str
    answer: str
    table: pd.DataFrame


def answers(tables):
    trend, products, branches, tenure, complaints, late, contact, rates, consent, value = tables
    latest = trend.iloc[-1]
    yield (f"Churn was {latest.rate:.2%} in {latest.cutoff:%B %Y}, a change of "
           f"{latest.change * 100:+.2f} percentage points from the previous cutoff.")
    yield (f"{products.iloc[0]['product']} loans had the highest churn rate at {products.iloc[0].rate:.2%} "
           f"and accounted for {products.iloc[0].losses:,} of {products.losses.sum():,} losses.")
    leaders = branches[branches.position == 1]
    yield "The highest observed branch rates were " + ", ".join(
        f"{r.branch} in {r.cutoff:%b %Y} ({r.rate:.2%})" for r in leaders.itertuples()
    ) + ". Records with an unknown branch are excluded."
    yield (f"Churn ranged from {tenure.rate.min():.2%} to {tenure.rate.max():.2%} across tenure groups. "
           "The groups differ substantially in size.")
    yield (f"Churn was {complaints.iloc[0].rate:.2%} with no complaints and "
           f"{complaints.iloc[-1].rate:.2%} with three or more. Only "
           f"{complaints.iloc[-1].observations:,} observations were in that last group.")
    yield (f"Churn rose from {late.iloc[0].rate:.2%} with on-time payments to "
           f"{late.iloc[-1].rate:.2%} with three late payments.")
    yield (f"Borrowers without recent contact had {contact.iloc[0].rate:.2%} churn versus "
           f"{contact.iloc[1].rate:.2%} with contact. This comparison cannot establish the effect of a call.")
    pairs = []
    for name, part in rates.groupby("product"):
        by_rate = part.set_index("higher_apr").rate.to_dict()
        if len(by_rate) == 2:
            pairs.append(f"{name} loans had {by_rate[True]:.2%} churn at or above 12% APR "
                         f"versus {by_rate[False]:.2%} below 12%.")
        else:
            pairs.append(f"{name} loans had only one APR band, so there is no within-product comparison.")
    yield " ".join(pairs)
    yield (f"At the latest historical cutoff, {consent.iloc[-1].contactable_share:.2%} of borrowers "
           "who later left had consented to contact.")
    yield (f"Departures across all four cohorts represented ${value.lost_customer_value.sum():,} "
           "in assumed annual customer value. This is neither a measured loss nor a recoverable amount.")


def display_table(table):
    out = table.copy()
    for name in ("rate", "contactable_share"):
        if name in out:
            out[name] = out[name].map(lambda x: f"{x:.2%}")
    if "change" in out:
        out.change = out.change.map(lambda x: "—" if x is None else f"{x * 100:+.2f} pp")
    if "lost_customer_value" in out:
        out.lost_customer_value = out.lost_customer_value.map(lambda x: f"${x:,}")
    if "complaints_capped_at_three" in out:
        out["complaints_capped_at_three"] = out["complaints_capped_at_three"].map(
            lambda n: "3+" if n == 3 else str(n))
    labels = {"complaints_capped_at_three": "Complaints", "higher_apr": "APR ≥ 12%",
              "contacted": "Recent contact", "rate": "Churn", "contactable_share": "Consent share",
              "lost_customer_value": "Assumed annual value", "position": "Rank"}
    return out.rename(columns=lambda name: labels.get(name, name.replace("_", " ").capitalize()))


def findings(db):
    script = (SQL / "analysis.sql").read_text(encoding="utf-8")
    questions = re.findall(r"^-- [0-9]+\. (.+)$", script, re.MULTILINE)
    cursor = db.execute(script)
    result = []
    while True:
        result.append(pd.DataFrame(cursor.fetchall(), columns=[col.name for col in cursor.description]))
        if not cursor.nextset():
            break
    return [Finding(q, answer, display_table(table))
            for q, answer, table in zip(questions, answers(result), result, strict=True)]


def markdown(items):
    lines = ["# Ten questions about borrower churn", "",
             "These SQL results use four historical cutoffs from January 2023 to July 2024. "
             "Each observation is an active borrower at one cutoff. A borrower may appear several times. "
             "The data are synthetic. Differences describe associations only. Changes are in percentage points (pp).",
             "", "[Run the queries](../sql/analysis.sql)"]
    for number, item in enumerate(items, 1):
        lines.extend(["", f"## {number}. {item.question}", "", item.answer, "",
                      "| " + " | ".join(item.table.columns) + " |",
                      "| " + " | ".join(["---"] * len(item.table.columns)) + " |"])
        for row in item.table.itertuples(index=False, name=None):
            lines.append("| " + " | ".join(map(str, row)) + " |")
    return "\n".join(lines) + "\n"
