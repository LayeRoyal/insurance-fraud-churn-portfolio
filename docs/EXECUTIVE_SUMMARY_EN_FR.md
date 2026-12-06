# Executive Summary / Sommaire exécutif

**Claims Fraud Detection & Policy Renewal Risk** · *Détection de la fraude aux sinistres et risque de non-renouvellement*
Prepared for property & casualty insurers in Quebec (e.g., Intact, Desjardins General Insurance) · *Préparé pour les assureurs de dommages du Québec (p. ex. Intact, Desjardins Assurances générales)*

---

## 🇨🇦 English

### The challenge
Personal lines insurers face two quiet profit leaks: **fraudulent or inflated claims** that pass standard adjudication, and **customers who do not renew** after a price increase or a poor claims experience. Investigators and retention teams can only act on a small share of cases, so the real question is *where to look first, and why*.

### What I built
An end-to-end analytics solution on a realistic **synthetic** Quebec insurance portfolio (25,000 customers, 38,000 policies, 15,700 claims): a SQL data layer, Python models (XGBoost, logistic regression, Isolation Forest), SHAP explanations for every score, and a Power BI command centre with adjustable cost assumptions.

### Key findings
- **Fraud triage works.** Reviewing only the **top 5% of scored claims** surfaces about **65% of fraudulent claims** (13x better than random). Simulated net savings after investigation costs: about **$569K** on the test sample.
- **Early-life claims and missing police reports are the strongest red flags.** Claims within 90 days of policy start are 3x more likely to be fraudulent. A small network of repair shops shows fraud rates of 16 to 25% vs a 3.9% average.
- **Churn is mostly a price-and-experience problem.** Customers hit by a large increase *while* priced above the market churn at **33% vs 14%**. A poor claims experience pushes churn from 14.5% to **47.5%**.
- **Retention targeting pays.** Contacting the 20% riskiest policies with a tailored offer returns about **3x** its cost in protected premium (simulation).

### Recommendations
1. Route top-5% risk claims to the SIU with an explainable reason sheet.
2. Add enhanced review rules for new policies and theft-like losses without police reports.
3. Run a monthly repair-shop fraud scorecard.
4. Moderate renewal increases for customers priced above market and call them proactively.
5. Treat claim settlement speed and satisfaction as a renewal KPI.

### Responsible use
Every flag is a reason to **investigate, not to deny**. Models are explainable (SHAP), and the design anticipates human review, fairness testing, and alignment with **Law 25** and **AMF** expectations on automated decision-making.

*Disclosure: all data is synthetic. Figures illustrate the method, not real-world results.*

---

## 🇨🇦 Français

### Le défi
Les assureurs de particuliers subissent deux fuites de rentabilité discrètes : les **réclamations frauduleuses ou gonflées** qui passent le processus normal de règlement, et les **clients qui ne renouvellent pas** après une hausse de prime ou une mauvaise expérience de sinistre. Les enquêteurs et les équipes de fidélisation ne peuvent traiter qu'une faible part des dossiers : la vraie question est donc *où regarder en premier, et pourquoi*.

### Ce que j'ai réalisé
Une solution analytique complète sur un portefeuille d'assurance québécois **synthétique** réaliste (25 000 clients, 38 000 polices, 15 700 sinistres) : une couche de données SQL, des modèles Python (XGBoost, régression logistique, Isolation Forest), des explications SHAP pour chaque score et un tableau de bord Power BI avec hypothèses de coûts ajustables.

### Principaux constats
- **Le triage de la fraude fonctionne.** En n'examinant que les **5 % de sinistres les mieux classés**, on repère environ **65 % des réclamations frauduleuses** (13 fois mieux que le hasard). Économies nettes simulées après les coûts d'enquête : environ **569 000 $** sur l'échantillon de test.
- **Les sinistres en début de contrat et l'absence de rapport de police sont les signaux les plus forts.** Une réclamation dans les 90 jours suivant l'émission est 3 fois plus souvent frauduleuse. Un petit réseau de garages affiche des taux de fraude de 16 à 25 % contre 3,9 % en moyenne.
- **L'attrition est surtout liée au prix et à l'expérience.** Les clients qui subissent une forte hausse *tout en* étant plus chers que le marché résilient à **33 % contre 14 %**. Une mauvaise expérience de sinistre fait passer l'attrition de 14,5 % à **47,5 %**.
- **Le ciblage de la fidélisation est rentable.** Joindre les 20 % de polices les plus à risque avec une offre adaptée rapporte environ **3 fois** son coût en primes protégées (simulation).

### Recommandations
1. Diriger les sinistres du 5 % supérieur vers l'unité des enquêtes spéciales, avec une fiche explicative.
2. Ajouter des règles d'examen renforcé pour les polices récentes et les vols sans rapport de police.
3. Produire mensuellement un tableau de bord de risque des garages partenaires.
4. Modérer les hausses de prime pour les clients plus chers que le marché et les contacter de façon proactive.
5. Suivre la rapidité de règlement et la satisfaction comme indicateurs de renouvellement.

### Utilisation responsable
Chaque alerte est une raison d'**enquêter, jamais de refuser**. Les modèles sont explicables (SHAP) et la conception prévoit une révision humaine, des tests d'équité et un alignement avec les attentes de la **Loi 25** et de l'**AMF** en matière de décisions automatisées.

*Avis : toutes les données sont synthétiques. Les chiffres illustrent la méthode, non des résultats réels.*
