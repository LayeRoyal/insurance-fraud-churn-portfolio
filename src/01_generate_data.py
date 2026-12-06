"""
01_generate_data.py
Generates a realistic SYNTHETIC Quebec P&C insurance dataset (no real personal data).

Tables produced (CSV, data/raw/):
  customers.csv  - demographics & relationship
  policies.csv   - one row per policy term up for renewal (target: churned)
  claims.csv     - claim history (target: is_fraud)

Hidden "ground truth" mechanisms are injected so models have real signal to find:
  * Fraud: new policies, late reporting, no police report, night-time losses,
           repeat claimants, recent address change, a small "ring" of suspicious repair shops,
           inflated and round-number amounts
  * Churn: big premium increases, uncompetitive price vs. market, slow/unsatisfying claims,
           short tenure, single-policy customers, direct-online channel, young age

Run:  python src/01_generate_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_CUSTOMERS = 25_000
OUT = Path("data/raw")
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(SEED)


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


# ------------------------------------------------------------------ CUSTOMERS
cities = ["Montreal", "Laval", "Longueuil", "Quebec City", "Gatineau",
          "Sherbrooke", "Trois-Rivieres", "Saguenay", "Levis", "Brossard"]
city_p = [0.34, 0.11, 0.09, 0.14, 0.07, 0.06, 0.05, 0.04, 0.05, 0.05]

cust = pd.DataFrame({"customer_id": np.arange(1, N_CUSTOMERS + 1)})
cust["age"] = np.clip(rng.normal(46, 15, N_CUSTOMERS), 18, 90).round().astype(int)
cust["gender"] = rng.choice(["F", "M", "X"], N_CUSTOMERS, p=[0.49, 0.49, 0.02])
cust["city"] = rng.choice(cities, N_CUSTOMERS, p=city_p)
cust["language"] = rng.choice(["FR", "EN"], N_CUSTOMERS, p=[0.78, 0.22])
cust["marital_status"] = rng.choice(["Single", "Married", "Common-law", "Divorced", "Widowed"],
                                    N_CUSTOMERS, p=[0.28, 0.34, 0.26, 0.08, 0.04])
cust["credit_band"] = rng.choice(["Poor", "Fair", "Good", "Excellent"], N_CUSTOMERS,
                                 p=[0.08, 0.22, 0.45, 0.25])
cust["acquisition_channel"] = rng.choice(["Broker", "Direct Online", "Call Centre", "Bank Partner"],
                                         N_CUSTOMERS, p=[0.42, 0.28, 0.12, 0.18])
max_tenure = np.minimum(cust["age"] - 18, 25) + 1
cust["tenure_years"] = np.round(np.minimum(rng.exponential(5.5, N_CUSTOMERS), max_tenure), 1)
cust["recent_address_change"] = rng.binomial(1, 0.07, N_CUSTOMERS)
cust["service_calls_12m"] = rng.poisson(1.3, N_CUSTOMERS)
cust["digital_engagement_score"] = np.clip(rng.normal(50, 20, N_CUSTOMERS), 0, 100).round(0)

# ------------------------------------------------------------------ POLICIES
n_pol = rng.choice([1, 2, 3], N_CUSTOMERS, p=[0.58, 0.31, 0.11])
pol = cust.loc[cust.index.repeat(n_pol), ["customer_id"]].reset_index(drop=True)
pol["policy_id"] = np.arange(100_000, 100_000 + len(pol))
pol["product"] = rng.choice(["Auto", "Home", "Tenant"], len(pol), p=[0.52, 0.30, 0.18])
pol = pol.merge(cust[["customer_id", "age", "tenure_years", "credit_band", "city",
                      "acquisition_channel", "service_calls_12m"]], on="customer_id")

policy_age_years = np.minimum(pol["tenure_years"].values, rng.uniform(0.2, 12, len(pol)))
renewal_date = pd.to_datetime("2024-01-01") + pd.to_timedelta(rng.integers(0, 365, len(pol)), unit="D")
pol["renewal_date"] = renewal_date
pol["start_date"] = renewal_date - pd.to_timedelta((policy_age_years * 365).astype(int) + 30, unit="D")

base = pol["product"].map({"Auto": 1350, "Home": 1150, "Tenant": 320}).values
age_f = np.where(pol["age"] < 25, 1.45, np.where(pol["age"] < 30, 1.15, 1.0))
credit_f = pol["credit_band"].map({"Poor": 1.25, "Fair": 1.08, "Good": 1.0, "Excellent": 0.92}).values
city_f = pol["city"].map(lambda c: 1.22 if c == "Montreal"
                         else 1.08 if c in ("Laval", "Longueuil", "Brossard") else 0.95).values
pol["annual_premium"] = np.round(base * age_f * credit_f * city_f * rng.lognormal(0, 0.12, len(pol)), 2)
pol["deductible"] = rng.choice([250, 500, 1000, 2000], len(pol), p=[0.15, 0.40, 0.35, 0.10])
pol["payment_frequency"] = rng.choice(["Monthly", "Annual"], len(pol), p=[0.64, 0.36])
pol["has_bundle_discount"] = rng.binomial(1, 0.35, len(pol))
pol["premium_increase_pct"] = np.round(np.clip(rng.normal(6, 7, len(pol)), -8, 40), 1)
pol["competitor_quote_diff_pct"] = np.round(rng.normal(0, 11, len(pol)), 1)  # + means we are pricier

# ------------------------------------------------------------------ CLAIMS
claim_lambda = pol["product"].map({"Auto": 0.30, "Home": 0.14, "Tenant": 0.07}).values
claim_lambda = (claim_lambda * (1 + 0.5 * (pol["age"] < 25).values)
                * np.clip((pol["renewal_date"] - pol["start_date"]).dt.days / 365, 0.5, 3).values / 1.1)
n_claims = rng.poisson(claim_lambda)
cl = pol.loc[pol.index.repeat(n_claims), ["policy_id", "customer_id", "product", "start_date",
                                         "renewal_date", "annual_premium"]].reset_index(drop=True)
cl = cl.merge(cust[["customer_id", "recent_address_change"]], on="customer_id", how="left")
cl["claim_id"] = np.arange(5_000_000, 5_000_000 + len(cl))

span_days = (cl["renewal_date"] - cl["start_date"]).dt.days.clip(lower=60).values
cl["claim_date"] = cl["start_date"] + pd.to_timedelta(
    (rng.beta(1.2, 1.0, len(cl)) * (span_days - 30)).astype(int) + 5, unit="D")

types = {"Auto": (["Collision", "Theft", "Glass", "Bodily Injury"], [0.55, 0.12, 0.25, 0.08]),
         "Home": (["Water Damage", "Fire", "Theft", "Wind/Hail"], [0.50, 0.12, 0.18, 0.20]),
         "Tenant": (["Theft", "Water Damage", "Fire"], [0.55, 0.35, 0.10])}
cl["claim_type"] = ""
for prod, (labels, p) in types.items():
    m = cl["product"] == prod
    cl.loc[m, "claim_type"] = rng.choice(labels, m.sum(), p=p)

# Repair / vendor network: 400 shops, 12 of them form a suspicious "ring"
N_SHOPS = 400
ring_shops = rng.choice(np.arange(1, N_SHOPS + 1), 12, replace=False)
cl["repair_shop_id"] = rng.integers(1, N_SHOPS + 1, len(cl))
ring_pick = rng.random(len(cl)) < 0.03
cl.loc[ring_pick, "repair_shop_id"] = rng.choice(ring_shops, ring_pick.sum())
in_ring = cl["repair_shop_id"].isin(ring_shops).astype(int)

cl["policy_age_at_claim_days"] = (cl["claim_date"] - cl["start_date"]).dt.days
cl["days_to_report"] = np.clip(rng.gamma(1.4, 2.8, len(cl)), 0, 60).round().astype(int)
cl["loss_hour"] = np.clip(rng.normal(14, 5.5, len(cl)), 0, 23).round().astype(int)
cl["police_report_filed"] = rng.binomial(
    1, np.where(cl["claim_type"].isin(["Theft", "Collision", "Bodily Injury"]), 0.78, 0.30))
cl["witness_count"] = rng.poisson(0.9, len(cl))
cl["prior_claims_3y"] = rng.poisson(0.35, len(cl))
cl["is_weekend"] = (cl["claim_date"].dt.dayofweek >= 5).astype(int)

# --- hidden fraud mechanism (logit) -----------------------------------------
new_pol = (cl["policy_age_at_claim_days"] < 90).astype(int)
late_report = (cl["days_to_report"] > 14).astype(int)
night = ((cl["loss_hour"] >= 23) | (cl["loss_hour"] <= 4)).astype(int)
theft_like = cl["claim_type"].isin(["Theft", "Collision", "Bodily Injury"]).astype(int)
no_police = ((cl["police_report_filed"] == 0) & (theft_like == 1)).astype(int)
fraud_logit = (-4.0 + 1.25 * new_pol + 0.95 * late_report + 0.70 * night + 1.00 * no_police
               + 0.35 * cl["prior_claims_3y"] + 1.9 * in_ring + 0.9 * cl["recent_address_change"]
               - 0.25 * np.minimum(cl["witness_count"], 3))
cl["is_fraud"] = (rng.random(len(cl)) < sigmoid(fraud_logit.values)).astype(int)

# claim amount: lognormal by type, inflated on fraud, with "round number" behaviour
amt_mu = cl["claim_type"].map({"Collision": 8.3, "Theft": 8.0, "Glass": 6.1, "Bodily Injury": 9.2,
                               "Water Damage": 8.6, "Fire": 10.0, "Wind/Hail": 8.4}).values
amount = rng.lognormal(amt_mu, 0.55) * np.where(cl["is_fraud"] == 1, rng.uniform(1.25, 2.1, len(cl)), 1.0)
round_it = (cl["is_fraud"] == 1) & (rng.random(len(cl)) < 0.55)
cl["claim_amount"] = np.where(round_it, np.round(amount, -2), np.round(amount, 2))
cl["claim_to_premium_ratio"] = (cl["claim_amount"] / cl["annual_premium"]).round(3)
cl["settlement_days"] = np.clip(rng.gamma(3.0, 7.0, len(cl)) + 10 * cl["is_fraud"], 1, 180).round().astype(int)
cl["claim_satisfaction"] = np.clip(
    np.round(rng.normal(3.9, 0.9, len(cl)) - 0.018 * cl["settlement_days"]), 1, 5).astype(int)
cl["claim_status"] = np.where(
    cl["is_fraud"] == 1,
    rng.choice(["Denied", "Paid", "Under Investigation"], len(cl), p=[0.35, 0.40, 0.25]),
    rng.choice(["Paid", "Denied", "Under Investigation"], len(cl), p=[0.92, 0.05, 0.03]))

claims = cl[["claim_id", "policy_id", "customer_id", "claim_date", "claim_type", "claim_amount",
             "claim_to_premium_ratio", "days_to_report", "loss_hour", "police_report_filed",
             "witness_count", "prior_claims_3y", "is_weekend", "repair_shop_id",
             "policy_age_at_claim_days", "settlement_days", "claim_satisfaction",
             "claim_status", "is_fraud"]].copy()

# ------------------------------------------------------------------ CHURN (policy-level target)
agg = cl.groupby("policy_id").agg(n_claims_term=("claim_id", "count"),
                                  avg_settle=("settlement_days", "mean"),
                                  avg_sat=("claim_satisfaction", "mean")).reset_index()
pol = pol.merge(agg, on="policy_id", how="left")
pol["n_claims_term"] = pol["n_claims_term"].fillna(0)
sat_penalty = np.where(pol["n_claims_term"] > 0, (4 - pol["avg_sat"].fillna(4)).clip(lower=0), 0)
settle_pen = np.where(pol["n_claims_term"] > 0, (pol["avg_settle"].fillna(20) - 25).clip(lower=0) / 20, 0)
multi = pol.groupby("customer_id")["policy_id"].transform("count")
channel_eff = pol["acquisition_channel"].map({"Broker": -0.45, "Bank Partner": -0.10,
                                              "Call Centre": 0.05, "Direct Online": 0.40}).values
churn_logit = (-1.70
               + 0.075 * pol["premium_increase_pct"]
               + 0.050 * pol["competitor_quote_diff_pct"]
               - 0.090 * np.minimum(pol["tenure_years"], 15)
               + 0.55 * sat_penalty + 0.45 * settle_pen
               + 0.25 * pol["service_calls_12m"].clip(upper=6)
               - 0.55 * (multi > 1) - 0.40 * pol["has_bundle_discount"]
               - 0.30 * (pol["payment_frequency"] == "Monthly")
               + 0.35 * (pol["age"] < 30) - 0.20 * (pol["age"] > 60)
               + channel_eff
               + 0.12 * (pol["n_claims_term"] >= 2)
               + 0.10 * (pol["premium_increase_pct"] > 15) * (pol["competitor_quote_diff_pct"] > 5))
pol["churned"] = (rng.random(len(pol)) < sigmoid(churn_logit)).astype(int)

policies = pol[["policy_id", "customer_id", "product", "start_date", "renewal_date", "annual_premium",
                "deductible", "payment_frequency", "has_bundle_discount", "premium_increase_pct",
                "competitor_quote_diff_pct", "churned"]].copy()

# ------------------------------------------------------------------ SAVE
for df, name in [(cust, "customers"), (policies, "policies"), (claims, "claims")]:
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"{name:10s} rows={len(df):>8,}  cols={df.shape[1]}")
print(f"Fraud rate (claims):   {claims.is_fraud.mean():.2%}")
print(f"Churn rate (policies): {policies.churned.mean():.2%}")
