-- Historical observations only. Each row represents one active borrower at a cutoff.
-- 1. How has churn changed since the last observation?
WITH rates AS (
  SELECT cutoff, count(*) AS borrowers, avg(churn) AS rate FROM clean.history GROUP BY cutoff
)
SELECT *, rate - lag(rate) OVER (ORDER BY cutoff) AS change FROM rates ORDER BY cutoff;

-- 2. Which loan types have the most churn?
SELECT product, count(*) AS observations, sum(churn) AS losses, avg(churn) AS rate
FROM clean.history GROUP BY product ORDER BY rate DESC;

-- 3. Which branches have the highest churn at each cutoff?
WITH branches AS (
  SELECT cutoff, branch, count(*) AS borrowers, avg(churn) AS rate
  FROM clean.history WHERE branch <> 'Unknown' GROUP BY cutoff, branch
)
SELECT *, dense_rank() OVER (PARTITION BY cutoff ORDER BY rate DESC) AS position
FROM branches ORDER BY cutoff, position;

-- 4. Does churn vary with customer tenure?
SELECT CASE WHEN tenure < 12 THEN 'Under 1 year' WHEN tenure < 36 THEN '1-3 years'
       ELSE '3+ years' END AS tenure_band, count(*) AS observations, avg(churn) AS rate
FROM clean.history GROUP BY 1 ORDER BY min(tenure);

-- 5. Does complaint frequency matter?
SELECT least(complaints, 3) AS complaints_capped_at_three, count(*) AS observations, avg(churn) AS rate
FROM clean.history GROUP BY 1 ORDER BY 1;

-- 6. How does churn vary with late payments?
SELECT late, count(*) AS observations, avg(churn) AS rate FROM clean.history GROUP BY late ORDER BY late;

-- 7. Do borrowers without recent contact leave more frequently?
SELECT contacts > 0 AS contacted, count(*) AS observations, avg(churn) AS rate
FROM clean.history GROUP BY 1;

-- 8. How does churn compare within each product for rates at or above 12% versus below 12%?
SELECT product, apr >= 12 AS higher_apr, count(*) AS observations, avg(churn) AS rate
FROM clean.history GROUP BY 1,2 ORDER BY 1,2;

-- 9. What share of lost customers had consented to contact?
SELECT cutoff, avg(consent::int) AS contactable_share FROM clean.history
WHERE churn = 1 GROUP BY cutoff ORDER BY cutoff;

-- 10. How much assumed annual customer value was associated with churn?
SELECT h.cutoff, sum(c.customer_value) AS lost_customer_value
FROM clean.history h JOIN clean.customers c ON c.id=h.customer_id
WHERE h.churn=1 GROUP BY h.cutoff ORDER BY h.cutoff;
