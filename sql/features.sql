-- Snapshot at the start of the cutoff day. Aggregate each event source independently.
WITH params AS (SELECT %s::date AS d),
pay AS (
    SELECT loan_id, count(*) FILTER (WHERE days_late > 0) AS n
    FROM clean.payments, params WHERE paid >= d-90 AND paid < d GROUP BY loan_id
), issues AS (
    SELECT customer_id, count(*) AS n FROM clean.complaints, params
    WHERE filed >= d-90 AND filed < d GROUP BY customer_id
), touch AS (
    SELECT customer_id, count(*) AS n FROM clean.interactions, params
    WHERE occurred >= d-90 AND occurred < d GROUP BY customer_id
)
SELECT d AS cutoff, c.id AS customer_id, l.product, c.branch, l.apr,
       (l.maturity-d)/30 AS months_left, (d-c.joined)/30 AS tenure,
       coalesce(pay.n,0) AS late, coalesce(issues.n,0) AS complaints,
       coalesce(touch.n,0) AS contacts, c.consent, c.customer_value
FROM clean.customers c JOIN clean.loans l ON c.id=l.customer_id
CROSS JOIN params
LEFT JOIN pay ON pay.loan_id=l.id
LEFT JOIN issues ON issues.customer_id=c.id
LEFT JOIN touch ON touch.customer_id=c.id
WHERE l.is_index AND l.opened < d AND l.maturity >= d AND (l.closed IS NULL OR l.closed >= d)
ORDER BY c.id;
