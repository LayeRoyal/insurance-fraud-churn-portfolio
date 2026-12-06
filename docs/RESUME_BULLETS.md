# Resume bullets (CV)

**Project line (under Projects):**
*Insurance Claims Fraud & Policy Churn Analytics | Python, SQL, XGBoost, SHAP, Power BI | github.com/LayeRoyal/insurance-fraud-churn-portfolio* (synthetic data)

## English (pick 3 or 4)
- Built an end-to-end fraud detection pipeline on 15.7K synthetic insurance claims (XGBoost vs. logistic regression vs. Isolation Forest, 33 engineered features); reviewing the **top 5% of scored claims captured 65% of fraud (13x lift)**, with a simulated **$569K net savings** after investigation costs.
- Developed a policy churn model on 38K policies (ROC-AUC 0.76) and a retention-campaign simulation: targeting the **top 20% risk segment captured 46% of churners** and returned a simulated **3.1x ROI** ($195K premium protected on $48K spend).
- Used SHAP and SQL (CTEs, window functions) to turn model outputs into business insights, e.g. customers hit by a >10% increase while priced above market **churn at 33% vs 14%**, and a 1-star claims experience lifts churn from 14.5% to 47.5%; identified a repair-shop network with 16 to 25% fraud rates vs a 3.9% baseline.
- Designed a 4-page Power BI command centre (star schema, **40+ DAX measures**, what-if cost parameters, drill-through, EN/FR bookmarks) and a bilingual executive summary translating results into 5 actionable recommendations for claims, pricing and retention teams.

## Français (choisir 3 ou 4)
- Conception d'un pipeline de détection de fraude sur 15,7 K sinistres synthétiques (XGBoost, régression logistique, Isolation Forest, 33 variables) : l'examen des **5 % de sinistres les mieux classés a permis de repérer 65 % des fraudes (gain de 13x)**, avec des **économies nettes simulées de 569 K$**.
- Modèle d'attrition sur 38 K polices (AUC 0,76) et simulation de campagne de fidélisation : le ciblage des **20 % les plus à risque a capturé 46 % des résiliations** pour un **rendement simulé de 3,1x** (195 K$ de primes protégées pour 48 K$ investis).
- Analyse SHAP et SQL (CTE, fonctions de fenêtrage) : les clients subissant une hausse de plus de 10 % tout en étant au-dessus du marché **résilient à 33 % contre 14 %**; un réseau de garages affiche 16 à 25 % de fraude contre 3,9 % en moyenne.
- Tableau de bord Power BI de 4 pages (schéma en étoile, **plus de 40 mesures DAX**, paramètres « et si », exploration détaillée, bascule FR/EN) et sommaire exécutif bilingue avec 5 recommandations.

## Honesty tips for interviews
- Always write "synthetic data" on the project line. Recruiters respect it, and it protects you if asked.
- Be ready to explain *why logistic regression beat XGBoost* (the data-generating process was log-linear) and *what you would do differently on real data* (out-of-time validation, as-of feature computation, fairness review). That answer shows more maturity than a bigger number.
- Metrics to memorise: 65% fraud captured in top 5%, 13x lift, 0.87 AUC (XGB) / 0.90 (logistic), churn AUC 0.76, 33% vs 14% price-squeeze churn, 3.1x simulated ROI.
