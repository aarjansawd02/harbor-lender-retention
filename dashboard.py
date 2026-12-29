from base64 import b64encode
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from retention.db import connect, decide, query
from retention.impact import BASE_RATE, approved_export, estimate
from retention.insights import findings
from retention.measurement import READY, compare_groups
from retention.publish import render_tour, tour_data
from retention.wording import Summary, provider, reword, verified_snapshot

st.set_page_config(page_title="Harbor | Customer retention", layout="wide")
st.html("<style>" + Path("retention/style.css").read_text(encoding="utf-8") + "</style>")

ICONS = {
    "people": "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M22 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75",
    "pulse": "M2 12h5l3-9 4 18 3-9h5",
    "check": "M8 4h-3v17h14V4h-3 M9 2h6v5H9z M8 14l3 3 5-6",
    "money": "M12 2v20 M17 6H9a3 3 0 0 0 0 6h6a3 3 0 0 1 0 6H7",
    "logo": "M4 4v16M20 4v16M4 13C10 13 14 7 20 7M4 18C10 18 14 12 20 12",
}


def icon(name):
    color = {"logo": "white", "money": "#85e5c6"}.get(name, "#08796a")
    cls, size = ("logo", 23) if name == "logo" else ("icon", 19)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
           f'fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" '
           f'stroke-linejoin="round"><path d="{ICONS[name]}"/></svg>')
    src = b64encode(svg.encode()).decode()
    return f'<span class="{cls}"><img width="{size}" height="{size}" alt="" src="data:image/svg+xml;base64,{src}"></span>'


def stats(items):
    cards = "".join(
        f'<div class="stat"><div class="split">{label}{icon(symbol)}</div>'
        f'<div class="value">{value}</div><div class="sub">{caption}</div></div>'
        for symbol, (label, value, caption) in zip(ICONS, items)
    )
    st.html(f'<div class="stats">{cards}</div>')


def heading(title, subtitle):
    st.html(f'<div class="overline">January 2025 &nbsp; / &nbsp; Retention campaign</div>'
            f'<h1>{escape(title)}</h1><div class="sub">{escape(subtitle)}</div>')


def go(page, customer=None):
    st.session_state.page = page
    if customer is not None:
        st.session_state.customer = int(customer)


def overview(queue, population, report):
    heading("Portfolio overview", "Review early closure risk over the next 90 days and plan this month’s outreach.")
    pending = queue[queue.status == "Pending"]
    stats([
        ("Active borrowers", f"{population.active:,.0f}", f"{population.consented:,.0f} consented to contact"),
        ("Average risk", f"{population.risk:.1%}", "Across active borrowers"),
        ("Awaiting review", str(len(pending)), f"Of {len(queue)} selected for outreach"),
        ("Estimated net value", f"${queue.expected_value.sum():,.0f}", "If the full queue is contacted"),
    ])
    left, right = st.columns([1.3, 1])
    with left:
        counts = queue.action.value_counts().reindex(
            ["Support call", "Rate review", "Payment check-in", "Service check-in"], fill_value=0
        ).sort_values(ascending=False)
        bars = "".join(
            f'<div class="bar"><span>{action}</span><div class="track">'
            f'<div style="width:{100 * count / max(counts.max(), 1):.1f}%"></div></div><b>{count}</b></div>'
            for action, count in counts.items()
        )
        st.html(f'<div class="panel"><h3>Suggested actions</h3><div class="sub">Borrowers by recommended next step</div>'
                f'<div class="chart">{bars}</div></div>')
    with right:
        legend, colors, offset = "", [], 0
        for label, color in [("Approved", "#08796a"), ("Skipped", "#e7a24f"), ("Pending", "#dbe5e9")]:
            count = int((queue.status == label).sum())
            end = offset + count * 100 / max(1, len(queue))
            colors.append(f"{color} {offset}% {end}%")
            offset = end
            legend += (f'<div class="split"><span><i class="dot" style="background:{color}"></i>'
                       f'{label}</span><b>{count}</b></div>')
        st.html(f'<div class="panel"><h3>Review progress</h3><div class="sub">Monthly limit of 100 contacts</div>'
                f'<div class="row"><div class="ring" style="background:conic-gradient({",".join(colors)})">'
                f'<div><b>{len(queue)-len(pending)}</b><span class="sub">reviewed</span></div></div>'
                f'<div class="legend">{legend}</div></div></div>')
    st.caption(f"Estimates assume a 20% chance of preventing a predicted loss. "
               f"{population.control:.0f} borrowers are held out at random for comparison. No messages are sent.")
    a, b = st.columns([3, 1])
    a.subheader("Next in line")
    b.button("Open full queue →", on_click=go, args=("Queue",), use_container_width=True)
    show_table(pending.head(5), "preview")
    with st.expander("Two-minute manager demo"):
        st.caption("Select Play tour to hear the narration. Captions stay on when you mute the audio.")
        if not queue.empty:
            if st.checkbox("Show the walkthrough"):
                with connect() as db:
                    html = render_tour(tour_data(db))
                st.components.v1.html(html, height=740, scrolling=True)
                st.download_button("Download offline demo", html, "DEMO.html", mime="text/html")
        else:
            st.info("This walkthrough needs a customer in the review queue.")
    with st.expander("How risk and value are calculated"):
        st.write("A loss means an early loan closure within 90 days, followed by no replacement "
                 "loan within 90 days of closing. Estimated net value is predicted risk × assumed "
                 "annual customer value × 20% minus the action cost.")
        st.write(f"Selected model — {report['model']}. July 2024 test results for consenting borrowers "
                 "are shown below. The top 100 are ranked by risk before cost filters and random assignment.")
        summary_table(pd.DataFrame(report["test"]).T[["Precision@100", "Recall@100", "PR-AUC", "AP"]], percent=True)
        st.caption("Precision is the share of the top 100 who left. Recall is the share of all losses "
                   "found in those 100. PR-AUC connects precision–recall points with straight lines. "
                   "Average precision (AP) weights precision by each increase in recall.")
    with st.expander("Ten questions about historical churn"):
        items = history_results()
        selected = st.selectbox("Business question", list(items))
        answer = items[selected]
        st.write(answer.answer)
        summary_table(answer.table, show_index=False)
        st.caption("Four snapshots from January 2023 through July 2024. Each observation represents "
                   "one active borrower at one cutoff. A borrower can appear more than once.")
        st.download_button("Download this result", answer.table.to_csv(index=False).encode("utf-8-sig"),
                           "historical-churn.csv", mime="text/csv")
    with st.expander("Data quality"):
        summary_table(pd.DataFrame(report["counts"]).T)
        st.caption("Missing branches are recorded as Unknown. Rejections include an orphan loan, "
                   "an invalid maturity and a payment before opening.")


@st.cache_data(ttl=300, show_spinner=False)
def history_results():
    with connect() as db:
        return {item.question: item for item in findings(db)}


def summary_table(table, percent=False, show_index=True):
    if percent:
        table = table.map(lambda value: f"{value:.1%}")
    st.html('<div style="overflow-x:auto">' + table.to_html(border=0, classes="summary", index=show_index) + '</div>')


def show_table(rows, key):
    if rows.empty:
        st.info("No borrowers match this view.")
        return
    if len(rows) > 10:
        page = st.selectbox("Ranks shown", range(0, len(rows), 10),
                            format_func=lambda i: f"Results {i+1}–{min(i+10, len(rows))}")
        rows = rows.iloc[page:page+10]
    for row in rows.itertuples():
        body, button = st.columns([6, 1])
        body.html(f'<div class="borrower"><b>#{row.rank}</b>'
                  f'<div><strong>{escape(row.full_name)}</strong><div class="sub">{row.product} · ID {row.customer_id}</div></div>'
                  f'<div><b>{row.risk:.1%}</b><div class="sub">90-day risk</div></div>'
                  f'<div>{row.action}<div class="sub">{row.status}</div></div>'
                  f'<div><b>${row.expected_value:,.0f}</b><div class="sub">Net estimate</div></div></div>')
        button.button("Review" if row.status == "Pending" else "View", key=f"{key}-{row.customer_id}",
                      on_click=go, args=("Review", row.customer_id), use_container_width=True)


def ranked(queue):
    heading("Customer queue", "Choose a customer to review their recommendation. Rank follows predicted risk.")
    a, b, c = st.columns([2, 1, 1])
    search = a.text_input("Find a customer", placeholder="Name or customer ID")
    status = b.selectbox("Review status", ["All", "Pending", "Approved", "Skipped"])
    action = c.selectbox("Action", ["All"] + sorted(queue.action.unique()))
    rows = queue[queue.full_name.str.contains(search.strip(), regex=False, case=False)
                 | (queue.customer_id.astype(str) == search.strip())]
    if status != "All":
        rows = rows[rows.status == status]
    if action != "All":
        rows = rows[rows.action == action]
    st.caption(f"Showing {len(rows)} of {len(queue)} borrowers")
    show_table(rows, "queue")


def planner(queue):
    heading("Campaign planner", "Explore potential returns without changing scores, rankings or review decisions.")
    left, right = st.columns(2)
    scope = left.selectbox("Include in estimate", ["Full queue", "Approved only", "Pending only"])
    rate = right.slider("Assumed share of losses prevented (%)", 0, 100, int(BASE_RATE * 100), 1) / 100
    rows = queue if scope == "Full queue" else queue[queue.status == scope.split()[0]]
    plan = estimate(rows, rate)
    stats([
        ("Proposed contacts", str(plan.count), scope),
        ("Losses prevented", f"{plan.saved:.1f}", f"At {rate:.0%} assumed success"),
        ("Outreach cost", f"${plan.cost:,.0f}", "Across selected actions"),
        ("Estimated net value", f"${plan.net:,.0f}", f"${plan.gross:,.0f} before costs"),
    ])
    if plan.count:
        left, right = st.columns([1.3, 1])
        with left:
            sums = rows.groupby("action").agg(Contacts=("customer_id", "size"), Cost=("cost", "sum"))
            sums["Net estimate"] = [estimate(rows[rows.action == name], rate).net for name in sums.index]
            sums["Cost"] = sums["Cost"].map(lambda value: f"${value:,.0f}")
            sums["Net estimate"] = sums["Net estimate"].map(lambda value: f"${value:,.2f}")
            st.subheader("Estimated return by action")
            summary_table(sums.rename_axis("Action").reset_index(), show_index=False)
        with right:
            threshold = plan.break_even
            needed = f"{threshold:.2%}" if threshold is not None else "Unavailable"
            st.html(f'<div class="panel"><h3>Break-even success rate</h3>'
                    f'<div class="value">{needed}</div><div class="sub">Outreach costs divided by '
                    f'${plan.at_risk:,.0f} in predicted lost value. Above this rate, estimated returns '
                    'exceed costs.</div></div>')
    else:
        st.info("No borrowers in this group yet. Choose a different group to explore its estimated return.")
    st.caption("These are hypothetical outcomes. The full queue includes skipped cases. "
               "The queue and individual customer pages always use the original 20% assumption.")
    with st.expander("How will we know if outreach helped?"):
        with connect() as db:
            effect = compare_groups(db)
            sizes = dict(db.execute("SELECT cohort, count(*) FROM clean.scores GROUP BY cohort").fetchall())
        st.write(f"Compare all {sizes.get('Review', 0)} borrowers assigned to review, including skips, "
                 f"with the {sizes.get('Control', 0)} randomly assigned to usual service. "
                 "Subtract the review group's churn rate from the control group's rate.")
        if effect is None:
            st.info(f"Outcomes pending. The snapshot stops at campaign launch. We need complete records "
                    f"for the 180 days before {READY:%B %d, %Y} to count early closures and returns.")
        else:
            st.write(f"Control churn {effect['control']:.1%} · Review churn {effect['review']:.1%}")
            st.write(f"Estimated reduction {100*effect['difference']:.2f} percentage points "
                     f"(95% interval {100*effect['low']:.2f} to {100*effect['high']:.2f}).")
    st.divider()
    st.subheader("Decision history")
    history = queue[queue.status != "Pending"].sort_values("decided_at", ascending=False)
    if history.empty:
        st.caption("No decisions recorded yet. Review a borrower to start the history.")
    else:
        history = history[["customer_id", "action", "status", "decided_at"]].copy()
        history.decided_at = pd.to_datetime(history.decided_at, utc=True).dt.strftime("%Y-%m-%d %H:%M")
        history.columns = ["Customer ID", "Action", "Decision", "Recorded (UTC)"]
        summary_table(history.set_index("Customer ID"))
    st.caption("The CSV includes only approved borrowers with current consent. No messages are sent.")
    st.download_button("Download approved actions", approved_export(queue), "approved-actions.csv",
                       mime="text/csv", disabled=not (queue.status == "Approved").any())


def manager_summary(row):
    name, _ = provider()
    cid = int(row.customer_id)
    key = (cid, name, row.reasons)
    st.subheader("Manager summary")
    st.caption(f"{name} · Local wording only. The model receives three facts and their risk directions.")
    stored = st.session_state.get("manager_summary")
    result = stored[1] if stored and stored[0] == key else None
    if st.button("Generate summary" if not result else "Regenerate summary", key=f"summary-{cid}"):
        with st.spinner("Checking source records and generating a summary…"):
            with connect() as db:
                source = verified_snapshot(db, cid, row.reasons)
            result = (reword(source, row.reasons) if source is not None else
                      Summary("", "Unavailable", "The record changed. Refresh the customer queue."))
            st.session_state.manager_summary = (key, result)
    if result is not None:
        if result.warning:
            st.warning(result.warning)
        if result.text:
            st.html(f'<div class="panel"><div class="overline">{escape(result.source)} · Facts checked</div>'
                    f'<p>{escape(result.text)}</p></div>')
        if result.source == "Template":
            st.caption("Showing a template. Check the local model service and try again.")


def review(queue):
    if queue.empty:
        st.info("No customers are available for review.")
        return
    ids = queue.customer_id.tolist()
    labels = {r.customer_id: f"#{r.rank}   ·   {r.full_name}   ·   ID {r.customer_id}" for r in queue.itertuples()}
    if st.session_state.get("customer") not in ids:
        st.session_state.customer = ids[0]
    cid = st.selectbox("Choose a customer", ids, key="customer", format_func=labels.get)
    row = queue[queue.customer_id == cid].iloc[0]
    with st.container(key=f"case_{cid}"):
        review_details(row, queue, cid)


def review_details(row, queue, cid):
    heading(row.full_name, f"{row['product']} loan  ·  {row.branch} branch  ·  Consent on file  ·  {row.status}")
    stats([
        ("Queue rank", f"#{row['rank']}", f"Of {len(queue)} borrowers"),
        ("90-day risk", f"{row.risk:.1%}", "Estimated chance of loss"),
        ("Action cost", f"${row.cost}", "Assumed per contact"),
        ("Estimated net value", f"${row.expected_value:,.0f}", f"Based on ${row.customer_value:,} value"),
    ])
    left, right = st.columns([1.3, 1])
    with left:
        factors = ""
        for reason in row.reasons:
            up = reason["impact"] > 0
            tag = "↑ Raises risk" if up else "↓ Lowers risk" if reason["impact"] < 0 else "Neutral"
            factors += (f'<div class="split item"><span>{escape(reason["fact"])}</span>'
                        f'<span class="{"up" if up else "down"}">{tag}</span></div>')
        st.html(f'<div class="panel"><h3>Why this score?</h3>'
                f'<div class="sub">Three strongest influences compared with the model baseline</div>{factors}</div>')
        st.caption("These factors describe model behavior. They do not establish why a customer will leave.")
        manager_summary(row)
    with right:
        guidance = {
            "Support call": "Ask about the recent complaint and offer to follow up on any open issues.",
            "Rate review": "Offer a conversation about the current rate. Make no promises about a change.",
            "Payment check-in": "Ask whether help with payment timing would be useful.",
            "Service check-in": "Check whether the borrower has questions about their loan.",
        }
        st.html(f'<div class="panel"><div class="overline">Suggested action</div><h3>{row.action}</h3>'
                f'<div class="sub">{guidance[row.action]}</div></div>')
        if row.status == "Pending":
            st.caption("Your decision is saved once. No message will be sent.")
            a, b = st.columns(2)
            for col, decision in [(a, "Approved"), (b, "Skipped")]:
                if col.button("Approve" if decision == "Approved" else "Skip", type="primary" if decision == "Approved" else "secondary",
                              key=f"{decision}-{cid}", use_container_width=True):
                    with connect() as db:
                        saved = decide(db, cid, decision)
                    if not saved:
                        st.warning("This decision could not be saved. Check consent or refresh the queue.")
                    else:
                        st.rerun()
        else:
            st.success(f"{row.status} · Decision recorded")
        remaining = queue[(queue.status == "Pending") & (queue.customer_id != cid)]
        if not remaining.empty:
            st.button("Next pending customer →", on_click=go, args=("Review", remaining.customer_id.iloc[0]))


st.html(f"""<div class="brand"><div class="identity">{icon("logo")}
Harbor<span class="wordmark">Customer retention</span></div>
<span class="tag"><i class="dot"></i>Synthetic data</span></div>""")
st.session_state.setdefault("page", "Overview")
pages = [("Overview", "Overview"), ("Queue", "Customer queue"), ("Review", "Review customer"),
         ("Planner", "Campaign planner")]
for col, (page, label) in zip(st.columns(len(pages)), pages):
    col.button(label, on_click=go, args=(page,), type="primary" if page == st.session_state.page else "secondary",
               use_container_width=True)

with connect() as db:
    queue = query(db, """
        SELECT s.*, c.full_name, c.branch, c.customer_value, c.consent, d.decided_at,
               coalesce(d.decision,'Pending') AS status
        FROM clean.scores s JOIN clean.customers c ON c.id=s.customer_id
        LEFT JOIN clean.decisions d USING(customer_id)
        WHERE s.cohort='Review' AND c.consent ORDER BY s.rank
    """)
    population = query(db, """
        SELECT count(*) AS active, count(*) FILTER (WHERE c.consent) AS consented, avg(risk) AS risk,
               count(*) FILTER (WHERE cohort='Control') AS control
        FROM clean.scores s JOIN clean.customers c ON c.id=s.customer_id
    """).iloc[0]
    report = db.execute("SELECT summary FROM clean.report").fetchone()[0]

if st.session_state.page == "Overview":
    overview(queue, population, report)
elif st.session_state.page == "Queue":
    ranked(queue)
elif st.session_state.page == "Planner":
    planner(queue)
else:
    review(queue)
