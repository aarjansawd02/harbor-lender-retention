CREATE TABLE clean.customers (
    LIKE raw.customers, PRIMARY KEY (id), CHECK (customer_value > 0)
);
CREATE TABLE clean.loans (
    LIKE raw.loans, PRIMARY KEY (id), FOREIGN KEY (customer_id) REFERENCES clean.customers,
    CHECK (maturity > opened AND (closed IS NULL OR closed >= opened))
);
CREATE UNIQUE INDEX one_index_loan ON clean.loans(customer_id) WHERE is_index;
CREATE TABLE clean.payments (
    LIKE raw.payments, PRIMARY KEY (id), FOREIGN KEY (loan_id) REFERENCES clean.loans,
    CHECK (days_late >= 0)
);
CREATE TABLE clean.complaints (
    LIKE raw.complaints, PRIMARY KEY (id), FOREIGN KEY (customer_id) REFERENCES clean.customers
);
CREATE TABLE clean.interactions (
    LIKE raw.interactions, PRIMARY KEY (id), FOREIGN KEY (customer_id) REFERENCES clean.customers
);
CREATE INDEX ON clean.payments(loan_id, paid);
CREATE INDEX ON clean.complaints(customer_id, filed);
CREATE INDEX ON clean.interactions(customer_id, occurred);
CREATE INDEX ON clean.loans(customer_id, opened);

INSERT INTO clean.customers
SELECT DISTINCT id, full_name, coalesce(branch, 'Unknown'), joined, consent, customer_value
FROM raw.customers;
INSERT INTO clean.loans
SELECT DISTINCT l.* FROM raw.loans l JOIN clean.customers c ON c.id = l.customer_id
WHERE l.opened >= c.joined AND l.maturity > l.opened
  AND (l.closed IS NULL OR l.closed >= l.opened);
INSERT INTO clean.payments
SELECT DISTINCT p.* FROM raw.payments p JOIN clean.loans l ON l.id = p.loan_id
WHERE p.paid >= l.opened AND (l.closed IS NULL OR p.paid <= l.closed);
INSERT INTO clean.complaints
SELECT DISTINCT f.* FROM raw.complaints f JOIN clean.customers c ON c.id = f.customer_id
WHERE f.filed >= c.joined;
INSERT INTO clean.interactions
SELECT DISTINCT i.* FROM raw.interactions i JOIN clean.customers c ON c.id = i.customer_id
WHERE i.occurred >= c.joined;
ANALYZE clean.payments;
ANALYZE clean.loans;

CREATE TABLE clean.history (
    cutoff date, customer_id int REFERENCES clean.customers, product text, branch text,
    apr float8, months_left int, tenure int, late int, complaints int, contacts int,
    consent boolean, churn int, PRIMARY KEY (cutoff, customer_id)
);
CREATE TABLE clean.scores (
    customer_id int PRIMARY KEY REFERENCES clean.customers, product text, risk float8 NOT NULL,
    reasons jsonb NOT NULL, action text NOT NULL, cost int, expected_value float8,
    cohort text NOT NULL CHECK (cohort IN ('Review','Control','Outside queue')),
    rank int UNIQUE,
    CHECK ((cohort = 'Review' AND rank IS NOT NULL AND rank BETWEEN 1 AND 100)
           OR (cohort <> 'Review' AND rank IS NULL))
);
CREATE TABLE clean.decisions (
    customer_id int PRIMARY KEY REFERENCES clean.scores, decision text NOT NULL
    CHECK (decision IN ('Approved','Skipped')), decided_at timestamptz DEFAULT now()
);
CREATE TABLE clean.report (summary jsonb NOT NULL);
