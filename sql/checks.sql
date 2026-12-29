SELECT
 (SELECT count(*) - count(DISTINCT id) FROM clean.customers) AS duplicate_customers,
 (SELECT count(*) - count(DISTINCT id) FROM clean.loans) AS duplicate_loans,
 (SELECT count(*) - count(DISTINCT id) FROM clean.payments) AS duplicate_payments,
 (SELECT count(*) - count(DISTINCT id) FROM clean.complaints) AS duplicate_complaints,
 (SELECT count(*) - count(DISTINCT id) FROM clean.interactions) AS duplicate_interactions,
 (SELECT count(*) FROM clean.loans l LEFT JOIN clean.customers c ON l.customer_id=c.id
  WHERE c.id IS NULL) AS orphan_loans,
 (SELECT count(*) FROM clean.loans l JOIN clean.customers c ON l.customer_id=c.id
  WHERE l.opened < c.joined OR l.maturity <= l.opened OR l.closed < l.opened) AS bad_loans,
 (SELECT count(*) FROM clean.payments p JOIN clean.loans l ON p.loan_id=l.id
  WHERE p.paid < l.opened OR p.paid > l.closed) AS bad_payments,
 (SELECT count(*) FROM clean.complaints f JOIN clean.customers c ON f.customer_id=c.id
  WHERE f.filed < c.joined) AS bad_complaints,
 (SELECT count(*) FROM clean.interactions i JOIN clean.customers c ON i.customer_id=c.id
  WHERE i.occurred < c.joined) AS bad_interactions;
