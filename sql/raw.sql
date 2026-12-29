CREATE SCHEMA raw;
CREATE SCHEMA clean;

CREATE TABLE raw.customers (
    id int, full_name text, branch text, joined date, consent boolean, customer_value int
);
CREATE TABLE raw.loans (
    id int, customer_id int, product text, opened date, maturity date,
    closed date, apr float8, is_index boolean
);
CREATE TABLE raw.payments (id int, loan_id int, paid date, days_late int);
CREATE TABLE raw.complaints (id int, customer_id int, filed date, topic text);
CREATE TABLE raw.interactions (id int, customer_id int, occurred date, channel text);
