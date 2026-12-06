-- =====================================================================
-- 02_analysis_queries.sql  |  Portable SQL - tested on SQLite, compatible with PostgreSQL
-- =====================================================================

-- Q1. Fraud rate and dollar exposure by claim type
SELECT claim_type,
       COUNT(*)                                        AS claims,
       SUM(is_fraud)                                   AS fraud_claims,
       ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2)      AS fraud_rate_pct,
       ROUND(SUM(CASE WHEN is_fraud = 1 THEN claim_amount END), 0) AS fraud_dollars
FROM claims
GROUP BY claim_type
ORDER BY fraud_rate_pct DESC;

-- Q2. Classic red flags: new policy x late report x no police report
SELECT CASE WHEN policy_age_at_claim_days < 90 THEN 'New policy (<90d)' ELSE 'Established' END AS policy_age_bucket,
       CASE WHEN days_to_report > 14 THEN 'Late report' ELSE 'Timely report' END               AS reporting,
       COUNT(*)                                    AS claims,
       ROUND(100.0 * AVG(is_fraud), 2)             AS fraud_rate_pct
FROM claims
GROUP BY 1, 2
ORDER BY fraud_rate_pct DESC;

-- Q3. Suspicious repair shops (min. volume) ranked by fraud rate, with window-function percentile
WITH shop AS (
    SELECT repair_shop_id, COUNT(*) AS claims, SUM(is_fraud) AS fraud_claims,
           1.0 * SUM(is_fraud) / COUNT(*) AS fraud_rate
    FROM claims
    GROUP BY repair_shop_id
    HAVING COUNT(*) >= 15
)
SELECT repair_shop_id, claims, fraud_claims,
       ROUND(100 * fraud_rate, 1)                         AS fraud_rate_pct,
       ROUND(PERCENT_RANK() OVER (ORDER BY fraud_rate), 2) AS pctile
FROM shop
ORDER BY fraud_rate DESC
LIMIT 15;

-- Q4. Repeat claimants: customers with 3+ claims and their share of fraud
WITH per_customer AS (
    SELECT customer_id, COUNT(*) AS n_claims, SUM(is_fraud) AS n_fraud, SUM(claim_amount) AS total_claimed
    FROM claims GROUP BY customer_id
)
SELECT CASE WHEN n_claims >= 3 THEN '3+ claims' WHEN n_claims = 2 THEN '2 claims' ELSE '1 claim' END AS segment,
       COUNT(*) AS customers, SUM(n_fraud) AS fraud_claims, ROUND(SUM(total_claimed), 0) AS dollars
FROM per_customer
GROUP BY 1 ORDER BY customers DESC;

-- Q5. Churn rate by acquisition channel and product
SELECT cu.acquisition_channel, p.product,
       COUNT(*)                                AS policies,
       ROUND(100.0 * AVG(p.churned), 1)        AS churn_pct,
       ROUND(SUM(p.annual_premium * p.churned), 0) AS premium_lost
FROM policies p
JOIN customers cu USING (customer_id)
GROUP BY cu.acquisition_channel, p.product
ORDER BY churn_pct DESC;

-- Q6. "Price squeeze" segment: big increase AND we are pricier than the market
SELECT CASE WHEN premium_increase_pct > 10 AND competitor_quote_diff_pct > 0
            THEN 'Price squeeze' ELSE 'Other' END AS segment,
       COUNT(*) AS policies,
       ROUND(100.0 * AVG(churned), 1) AS churn_pct,
       ROUND(AVG(annual_premium), 0)  AS avg_premium
FROM policies
GROUP BY 1;

-- Q7. Multi-policy (bundle) customers retain better
WITH n AS (
    SELECT customer_id, COUNT(*) AS n_policies FROM policies GROUP BY customer_id
)
SELECT CASE WHEN n.n_policies > 1 THEN 'Multi-policy' ELSE 'Single policy' END AS segment,
       COUNT(*) AS policies, ROUND(100.0 * AVG(p.churned), 1) AS churn_pct
FROM policies p JOIN n USING (customer_id)
GROUP BY 1;

-- Q8. Does a poor claim experience drive churn? (claim satisfaction vs. renewal)
SELECT ROUND(a.avg_sat) AS avg_satisfaction, COUNT(*) AS policies,
       ROUND(100.0 * AVG(p.churned), 1) AS churn_pct
FROM policies p
JOIN (SELECT policy_id, AVG(claim_satisfaction) AS avg_sat FROM claims GROUP BY policy_id) a USING (policy_id)
GROUP BY 1 ORDER BY 1;
