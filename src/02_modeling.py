"""
02_modeling.py
End-to-end modeling for two business problems:
  A) Claim FRAUD detection  (claim level, imbalanced, supervised + unsupervised anomaly score)
  B) Policy CHURN prediction (policy level) with a retention-campaign ROI simulation
Outputs: metrics (reports/metrics.json), SHAP + evaluation figures (reports/figures/),
         scored tables for Power BI (data/processed/).
Run:  python src/02_modeling.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, precision_recall_curve,
                             roc_auc_score, roc_curve)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

SEED = 42
RAW, PROC, FIG = Path("data/raw"), Path("data/processed"), Path("reports/figures")
for p in (PROC, FIG):
    p.mkdir(parents=True, exist_ok=True)
metrics = {}

customers = pd.read_csv(RAW / "customers.csv")
policies = pd.read_csv(RAW / "policies.csv", parse_dates=["start_date", "renewal_date"])
claims = pd.read_csv(RAW / "claims.csv", parse_dates=["claim_date"])


def top_k_stats(y_true, score, frac):
    """Precision and lift when reviewing only the top `frac` highest-scored cases."""
    k = max(1, int(len(y_true) * frac))
    idx = np.argsort(-score)[:k]
    precision = y_true[idx].mean()
    return precision, precision / y_true.mean(), y_true[idx].sum() / y_true.sum()


# =====================================================================
# A) FRAUD DETECTION
# =====================================================================
fraud = (claims.merge(policies[["policy_id", "product", "annual_premium", "deductible"]], on="policy_id")
              .merge(customers[["customer_id", "age", "city", "credit_band", "recent_address_change",
                                "tenure_years"]], on="customer_id"))

# --- feature engineering (only information available at claim time: no leakage) ---
fraud["new_policy_flag"] = (fraud["policy_age_at_claim_days"] < 90).astype(int)
fraud["late_report_flag"] = (fraud["days_to_report"] > 14).astype(int)
fraud["night_loss_flag"] = ((fraud["loss_hour"] >= 23) | (fraud["loss_hour"] <= 4)).astype(int)
fraud["round_amount_flag"] = (fraud["claim_amount"] % 100 == 0).astype(int)
fraud["no_police_on_theft_like"] = ((fraud["police_report_filed"] == 0) &
                                    fraud["claim_type"].isin(["Theft", "Collision", "Bodily Injury"])).astype(int)
fraud["log_amount"] = np.log1p(fraud["claim_amount"])
# vendor risk: out-of-fold-safe target encoding is better in production; here use claim volume per shop
fraud["shop_claim_volume"] = fraud.groupby("repair_shop_id")["claim_id"].transform("count")
fraud["claims_per_customer"] = fraud.groupby("customer_id")["claim_id"].transform("count")

num_f = ["claim_amount", "log_amount", "claim_to_premium_ratio", "days_to_report", "loss_hour",
         "police_report_filed", "witness_count", "prior_claims_3y", "is_weekend",
         "policy_age_at_claim_days", "age", "tenure_years", "annual_premium", "deductible",
         "recent_address_change", "new_policy_flag", "late_report_flag", "night_loss_flag",
         "round_amount_flag", "no_police_on_theft_like", "shop_claim_volume", "claims_per_customer"]
X_f = pd.concat([fraud[num_f],
                 pd.get_dummies(fraud[["claim_type", "product", "credit_band"]], drop_first=True).astype(int)],
                axis=1)
y_f = fraud["is_fraud"].values

Xtr, Xte, ytr, yte, idx_tr, idx_te = train_test_split(
    X_f, y_f, fraud.index, test_size=0.25, stratify=y_f, random_state=SEED)

# Unsupervised anomaly score (what you'd use with NO labels)
iso = IsolationForest(n_estimators=300, contamination=0.04, random_state=SEED).fit(Xtr)
iso_score = -iso.score_samples(Xte)
metrics["fraud_isolation_forest_auc"] = round(roc_auc_score(yte, iso_score), 4)

# Baseline vs. gradient boosting
logit = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced"))
logit.fit(Xtr, ytr)
metrics["fraud_logistic_auc"] = round(roc_auc_score(yte, logit.predict_proba(Xte)[:, 1]), 4)

spw = (ytr == 0).sum() / (ytr == 1).sum()
xgb_f = XGBClassifier(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.85,
                      colsample_bytree=0.85, scale_pos_weight=spw, eval_metric="aucpr",
                      random_state=SEED, n_jobs=-1)
xgb_f.fit(Xtr, ytr)
p_f = xgb_f.predict_proba(Xte)[:, 1]
metrics["fraud_xgb_auc"] = round(roc_auc_score(yte, p_f), 4)
metrics["fraud_xgb_pr_auc"] = round(average_precision_score(yte, p_f), 4)
metrics["fraud_base_rate"] = round(float(yte.mean()), 4)
for frac in (0.05, 0.10):
    prec, lift, recall = top_k_stats(yte, p_f, frac)
    metrics[f"fraud_top{int(frac*100)}pct_precision"] = round(float(prec), 4)
    metrics[f"fraud_top{int(frac*100)}pct_lift"] = round(float(lift), 2)
    metrics[f"fraud_top{int(frac*100)}pct_recall"] = round(float(recall), 4)

# Business threshold: investigation costs $350/case, avg. fraud saving = avg fraudulent claim amount
cost_case = 350
avg_fraud_amt = fraud.loc[fraud.is_fraud == 1, "claim_amount"].mean()
te_amount = fraud.loc[idx_te, "claim_amount"].values
best = max(((t, (yte[p_f >= t] * te_amount[p_f >= t]).sum() * 0.8 - cost_case * (p_f >= t).sum())
            for t in np.linspace(0.05, 0.95, 91)), key=lambda x: x[1])
metrics["fraud_best_threshold"] = round(float(best[0]), 2)
metrics["fraud_net_savings_test_cad"] = round(float(best[1]), 0)
metrics["fraud_cases_flagged_test"] = int((p_f >= best[0]).sum())
metrics["fraud_avg_fraud_claim_cad"] = round(float(avg_fraud_amt), 0)

# Figures: ROC + PR
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
for name, s in [("XGBoost", p_f), ("Logistic", logit.predict_proba(Xte)[:, 1]), ("IsolationForest", iso_score)]:
    fpr, tpr, _ = roc_curve(yte, s)
    ax[0].plot(fpr, tpr, label=f"{name} (AUC {roc_auc_score(yte, s):.3f})")
    pr, rc, _ = precision_recall_curve(yte, s)
    ax[1].plot(rc, pr, label=name)
ax[0].plot([0, 1], [0, 1], "k--", lw=0.8)
ax[0].set(title="Fraud - ROC", xlabel="FPR", ylabel="TPR")
ax[1].set(title="Fraud - Precision/Recall", xlabel="Recall", ylabel="Precision")
ax[0].legend(); ax[1].legend(); plt.tight_layout()
plt.savefig(FIG / "fraud_roc_pr.png", dpi=150); plt.close()

# SHAP
expl_f = shap.TreeExplainer(xgb_f)
sv_f = expl_f.shap_values(Xte)
plt.figure(); shap.summary_plot(sv_f, Xte, show=False, max_display=15)
plt.title("Fraud model - SHAP summary"); plt.tight_layout()
plt.savefig(FIG / "fraud_shap_summary.png", dpi=150, bbox_inches="tight"); plt.close()
plt.figure(); shap.summary_plot(sv_f, Xte, plot_type="bar", show=False, max_display=15)
plt.tight_layout(); plt.savefig(FIG / "fraud_shap_bar.png", dpi=150, bbox_inches="tight"); plt.close()

# Local explanation for the highest-risk claim (waterfall = "why was THIS claim flagged?")
top_i = int(np.argmax(p_f))
plt.figure()
shap.plots.waterfall(shap.Explanation(values=sv_f[top_i], base_values=expl_f.expected_value,
                                      data=Xte.iloc[top_i].values, feature_names=list(Xte.columns)),
                     show=False, max_display=12)
plt.tight_layout(); plt.savefig(FIG / "fraud_shap_waterfall_top_claim.png", dpi=150, bbox_inches="tight"); plt.close()

# Score ALL claims for Power BI (in-sample scores flagged by a split column)
fraud_scored = fraud[["claim_id", "policy_id", "customer_id", "claim_date", "claim_type", "claim_amount",
                      "repair_shop_id", "claim_status", "is_fraud"]].copy()
fraud_scored["fraud_probability"] = xgb_f.predict_proba(X_f)[:, 1]
fraud_scored["anomaly_score"] = -iso.score_samples(X_f)
fraud_scored["risk_tier"] = pd.cut(fraud_scored["fraud_probability"], [-0.01, 0.3, 0.6, 1.01],
                                   labels=["Low", "Medium", "High"])
fraud_scored["dataset_split"] = np.where(fraud_scored.index.isin(idx_te), "Test", "Train")
fraud_scored.to_csv(PROC / "fraud_scored.csv", index=False)

# Vendor ring analysis (network-style insight)
shop = (fraud.groupby("repair_shop_id").agg(claims=("claim_id", "count"), fraud_claims=("is_fraud", "sum"))
             .assign(fraud_rate=lambda d: d.fraud_claims / d.claims).sort_values("fraud_rate", ascending=False))
shop[shop.claims >= 15].head(20).to_csv(PROC / "suspicious_shops.csv")

# =====================================================================
# B) CHURN PREDICTION
# =====================================================================
cl_agg = claims.groupby("policy_id").agg(n_claims_term=("claim_id", "count"),
                                         total_claimed=("claim_amount", "sum"),
                                         avg_settle_days=("settlement_days", "mean"),
                                         avg_claim_sat=("claim_satisfaction", "mean"),
                                         any_denied=("claim_status", lambda s: int((s == "Denied").any()))
                                         ).reset_index()
ch = (policies.merge(customers, on="customer_id", how="left").merge(cl_agg, on="policy_id", how="left"))
ch["n_policies_customer"] = ch.groupby("customer_id")["policy_id"].transform("count")
for c in ["n_claims_term", "total_claimed", "any_denied"]:
    ch[c] = ch[c].fillna(0)
ch["avg_settle_days"] = ch["avg_settle_days"].fillna(0)
ch["avg_claim_sat"] = ch["avg_claim_sat"].fillna(ch["avg_claim_sat"].median())
ch["had_claim_flag"] = (ch["n_claims_term"] > 0).astype(int)
ch["price_squeeze"] = ((ch["premium_increase_pct"] > 10) & (ch["competitor_quote_diff_pct"] > 0)).astype(int)
ch["monthly_payer"] = (ch["payment_frequency"] == "Monthly").astype(int)
ch["loss_ratio_proxy"] = ch["total_claimed"] / ch["annual_premium"]

num_c = ["age", "tenure_years", "annual_premium", "deductible", "has_bundle_discount", "premium_increase_pct",
         "competitor_quote_diff_pct", "service_calls_12m", "digital_engagement_score", "n_claims_term",
         "avg_settle_days", "avg_claim_sat", "any_denied", "n_policies_customer", "had_claim_flag",
         "price_squeeze", "monthly_payer", "loss_ratio_proxy", "recent_address_change"]
X_c = pd.concat([ch[num_c], pd.get_dummies(ch[["product", "acquisition_channel", "credit_band", "language"]],
                                           drop_first=True).astype(int)], axis=1)
y_c = ch["churned"].values
Xtr_c, Xte_c, ytr_c, yte_c, idx_tr_c, idx_te_c = train_test_split(
    X_c, y_c, ch.index, test_size=0.25, stratify=y_c, random_state=SEED)

logit_c = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000))
logit_c.fit(Xtr_c, ytr_c)
metrics["churn_logistic_auc"] = round(roc_auc_score(yte_c, logit_c.predict_proba(Xte_c)[:, 1]), 4)

xgb_c = XGBClassifier(n_estimators=500, max_depth=4, learning_rate=0.04, subsample=0.85,
                      colsample_bytree=0.85, eval_metric="auc", random_state=SEED, n_jobs=-1)
xgb_c.fit(Xtr_c, ytr_c)
p_c = xgb_c.predict_proba(Xte_c)[:, 1]
metrics["churn_xgb_auc"] = round(roc_auc_score(yte_c, p_c), 4)
metrics["churn_xgb_pr_auc"] = round(average_precision_score(yte_c, p_c), 4)
metrics["churn_base_rate"] = round(float(yte_c.mean()), 4)
for frac in (0.10, 0.20):
    prec, lift, recall = top_k_stats(yte_c, p_c, frac)
    metrics[f"churn_top{int(frac*100)}pct_precision"] = round(float(prec), 4)
    metrics[f"churn_top{int(frac*100)}pct_lift"] = round(float(lift), 2)
    metrics[f"churn_top{int(frac*100)}pct_recall"] = round(float(recall), 4)

# Retention ROI simulation: contact top 20% at $25/contact; offer saves 20% of would-be churners.
prem_te = ch.loc[idx_te_c, "annual_premium"].values
k = int(len(yte_c) * 0.20)
top = np.argsort(-p_c)[:k]
saved = yte_c[top].sum() * 0.20
revenue_saved = (yte_c[top] * prem_te[top]).sum() * 0.20
cost = 25 * k
metrics["churn_campaign_contacts_test"] = k
metrics["churn_campaign_policies_saved_test"] = round(float(saved), 1)
metrics["churn_campaign_premium_saved_cad"] = round(float(revenue_saved), 0)
metrics["churn_campaign_cost_cad"] = float(cost)
metrics["churn_campaign_roi"] = round(float((revenue_saved - cost) / cost), 2)

fig, ax = plt.subplots(1, 2, figsize=(11, 4))
for name, s in [("XGBoost", p_c), ("Logistic", logit_c.predict_proba(Xte_c)[:, 1])]:
    fpr, tpr, _ = roc_curve(yte_c, s)
    ax[0].plot(fpr, tpr, label=f"{name} (AUC {roc_auc_score(yte_c, s):.3f})")
ax[0].plot([0, 1], [0, 1], "k--", lw=0.8); ax[0].set(title="Churn - ROC", xlabel="FPR", ylabel="TPR"); ax[0].legend()
dec = pd.DataFrame({"y": yte_c, "p": p_c})
dec["decile"] = pd.qcut(dec["p"].rank(method="first", ascending=False), 10, labels=range(1, 11))
dec.groupby("decile", observed=True)["y"].mean().plot(kind="bar", ax=ax[1], color="#2F6DB5")
ax[1].axhline(yte_c.mean(), color="red", ls="--", label="Base rate"); ax[1].legend()
ax[1].set(title="Churn rate by risk decile (1 = riskiest)", ylabel="Actual churn rate")
plt.tight_layout(); plt.savefig(FIG / "churn_roc_deciles.png", dpi=150); plt.close()

expl_c = shap.TreeExplainer(xgb_c)
sv_c = expl_c.shap_values(Xte_c)
plt.figure(); shap.summary_plot(sv_c, Xte_c, show=False, max_display=15)
plt.title("Churn model - SHAP summary"); plt.tight_layout()
plt.savefig(FIG / "churn_shap_summary.png", dpi=150, bbox_inches="tight"); plt.close()
plt.figure(); shap.dependence_plot("premium_increase_pct", sv_c, Xte_c, interaction_index="competitor_quote_diff_pct",
                                   show=False)
plt.tight_layout(); plt.savefig(FIG / "churn_shap_dependence_price.png", dpi=150, bbox_inches="tight"); plt.close()

# Top reasons per policy ("reason codes" for retention agents)
sv_all = expl_c.shap_values(X_c)
reason_idx = np.argsort(-sv_all, axis=1)[:, :3]
cols = np.array(X_c.columns)
churn_scored = ch[["policy_id", "customer_id", "product", "city", "age", "acquisition_channel", "annual_premium",
                   "premium_increase_pct", "competitor_quote_diff_pct", "renewal_date", "churned"]].copy()
churn_scored["churn_probability"] = xgb_c.predict_proba(X_c)[:, 1]
churn_scored["risk_decile"] = pd.qcut(churn_scored["churn_probability"].rank(method="first", ascending=False),
                                      10, labels=range(1, 11)).astype(int)
for j in range(3):
    churn_scored[f"reason_{j+1}"] = cols[reason_idx[:, j]]
churn_scored["dataset_split"] = np.where(churn_scored.index.isin(idx_te_c), "Test", "Train")
churn_scored.to_csv(PROC / "churn_scored.csv", index=False)

# Global importance tables for the report
pd.DataFrame({"feature": Xte.columns, "mean_abs_shap": np.abs(sv_f).mean(0)}).sort_values(
    "mean_abs_shap", ascending=False).to_csv(PROC / "fraud_shap_importance.csv", index=False)
pd.DataFrame({"feature": Xte_c.columns, "mean_abs_shap": np.abs(sv_c).mean(0)}).sort_values(
    "mean_abs_shap", ascending=False).to_csv(PROC / "churn_shap_importance.csv", index=False)

Path("reports").mkdir(exist_ok=True)
with open("reports/metrics.json", "w") as f:
    json.dump(metrics, f, indent=2)
print(json.dumps(metrics, indent=2))
