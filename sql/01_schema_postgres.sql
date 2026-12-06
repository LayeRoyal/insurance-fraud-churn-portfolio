-- =====================================================================
-- 01_schema_postgres.sql  |  Insurance Fraud & Churn  |  PostgreSQL 14+
-- Star-ish schema. Load the CSVs from data/raw with \copy (see bottom).
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS insurance;
SET search_path TO insurance;

CREATE TABLE customers (
    customer_id               INT PRIMARY KEY,
    age                       SMALLINT CHECK (age BETWEEN 16 AND 110),
    gender                    CHAR(1),
    city                      VARCHAR(40),
    language                  CHAR(2),
    marital_status            VARCHAR(20),
    credit_band               VARCHAR(12),
    acquisition_channel       VARCHAR(20),
    tenure_years              NUMERIC(4,1),
    recent_address_change     SMALLINT,
    service_calls_12m         SMALLINT,
    digital_engagement_score  NUMERIC(5,1)
);

CREATE TABLE policies (
    policy_id                  INT PRIMARY KEY,
    customer_id                INT NOT NULL REFERENCES customers(customer_id),
    product                    VARCHAR(10) NOT NULL,
    start_date                 DATE NOT NULL,
    renewal_date               DATE NOT NULL,
    annual_premium             NUMERIC(10,2),
    deductible                 INT,
    payment_frequency          VARCHAR(10),
    has_bundle_discount        SMALLINT,
    premium_increase_pct       NUMERIC(5,1),
    competitor_quote_diff_pct  NUMERIC(5,1),
    churned                    SMALLINT NOT NULL            -- target B
);

CREATE TABLE claims (
    claim_id                   INT PRIMARY KEY,
    policy_id                  INT NOT NULL REFERENCES policies(policy_id),
    customer_id                INT NOT NULL REFERENCES customers(customer_id),
    claim_date                 DATE NOT NULL,
    claim_type                 VARCHAR(20),
    claim_amount               NUMERIC(12,2),
    claim_to_premium_ratio     NUMERIC(8,3),
    days_to_report             SMALLINT,
    loss_hour                  SMALLINT,
    police_report_filed        SMALLINT,
    witness_count              SMALLINT,
    prior_claims_3y            SMALLINT,
    is_weekend                 SMALLINT,
    repair_shop_id             INT,
    policy_age_at_claim_days   INT,
    settlement_days            SMALLINT,
    claim_satisfaction         SMALLINT,
    claim_status               VARCHAR(20),
    is_fraud                   SMALLINT NOT NULL            -- target A
);

CREATE INDEX idx_policies_customer ON policies(customer_id);
CREATE INDEX idx_claims_policy     ON claims(policy_id);
CREATE INDEX idx_claims_shop       ON claims(repair_shop_id);
CREATE INDEX idx_claims_date       ON claims(claim_date);

-- Load (run from the project root in psql):
-- \copy customers FROM 'data/raw/customers.csv' CSV HEADER
-- \copy policies  FROM 'data/raw/policies.csv'  CSV HEADER
-- \copy claims    FROM 'data/raw/claims.csv'    CSV HEADER

-- Data-quality checks to run after loading
-- SELECT COUNT(*) FROM claims c LEFT JOIN policies p USING (policy_id) WHERE p.policy_id IS NULL;   -- expect 0
-- SELECT COUNT(*) FROM claims WHERE claim_amount <= 0;                                              -- expect 0
-- SELECT COUNT(*) FROM policies WHERE renewal_date <= start_date;                                   -- expect 0
