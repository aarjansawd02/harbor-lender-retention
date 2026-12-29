WITH params AS (SELECT %s::date AS d)
SELECT l.customer_id, CASE WHEN l.closed >= d AND l.closed < d+90 AND l.closed < l.maturity
    AND NOT EXISTS (
        SELECT 1 FROM clean.loans r WHERE r.customer_id=l.customer_id AND r.id<>l.id
        AND r.opened BETWEEN l.closed AND l.closed+90
    ) THEN 1 ELSE 0 END AS churn
FROM clean.loans l, params WHERE l.is_index;
