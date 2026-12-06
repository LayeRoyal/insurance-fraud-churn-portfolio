# Power BI Dashboard: Data Model, DAX and Layout

Dashboard name: **Claims Fraud & Renewal Risk Command Centre**
Audience: Special Investigations Unit (SIU) leads, retention managers, VP Claims / Personal Lines.

---

## 1. Data to import (Get Data > Text/CSV)

| Power BI table | Source file | Grain | Role |
|---|---|---|---|
| `DimCustomer` | `data/raw/customers.csv` | 1 row / customer | Dimension |
| `FactPolicy` | `data/processed/churn_scored.csv` | 1 row / policy term | Fact (renewals + churn score + reason codes) |
| `FactClaims` | `data/processed/fraud_scored.csv` | 1 row / claim | Fact (claims + fraud score) |
| `DimShop` | `data/processed/suspicious_shops.csv` | 1 row / repair shop | Dimension (optional) |
| `DimDate` | DAX calculated table (below) | 1 row / day | Dimension |

Power Query steps (all tables): set data types, trim text, `claim_date` and `renewal_date` as **Date**, `risk_tier` as **Text**, `risk_decile` as **Whole Number**. Disable auto date/time in Options.

## 2. Relationships (star schema, single-direction filtering)

```
DimDate[Date]            1 ──► *  FactClaims[claim_date]     (active)
DimDate[Date]            1 ──► *  FactPolicy[renewal_date]   (active)
DimCustomer[customer_id] 1 ──► *  FactPolicy[customer_id]
FactPolicy[policy_id]    1 ──► *  FactClaims[policy_id]
DimShop[repair_shop_id]  1 ──► *  FactClaims[repair_shop_id]
```

If `FactPolicy[policy_id]` is flagged as having duplicates, confirm the file is the 38,167-row `churn_scored.csv` (policy_id is unique there).

## 3. DAX calculated table and columns

```DAX
DimDate =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2012, 1, 1 ), DATE ( 2025, 3, 31 ) ),
    "Year", YEAR ( [Date] ),
    "Month Number", MONTH ( [Date] ),
    "Month", FORMAT ( [Date], "MMM" ),
    "Year-Month", FORMAT ( [Date], "YYYY-MM" ),
    "Quarter", "Q" & QUARTER ( [Date] )
)
```

Mark `DimDate` as the date table (Table tools > Mark as date table > `Date`). Sort `Month` by `Month Number`.

```DAX
-- DimCustomer calculated columns
Age Band =
SWITCH ( TRUE (),
    DimCustomer[age] < 25, "18-24",
    DimCustomer[age] < 35, "25-34",
    DimCustomer[age] < 50, "35-49",
    DimCustomer[age] < 65, "50-64",
    "65+" )

Tenure Band =
SWITCH ( TRUE (),
    DimCustomer[tenure_years] < 1, "< 1 yr",
    DimCustomer[tenure_years] < 3, "1-3 yrs",
    DimCustomer[tenure_years] < 7, "3-7 yrs",
    "7+ yrs" )

-- FactPolicy calculated column
Price Squeeze =
IF ( FactPolicy[premium_increase_pct] > 10 && FactPolicy[competitor_quote_diff_pct] > 0,
     "Price squeeze", "Other" )
```

## 4. What-if parameters (Modeling > New parameter)

| Parameter | Range | Default | Resulting measure |
|---|---|---|---|
| Cost per Investigation (CAD) | 100 to 1,000, step 50 | 350 | `[Cost per Investigation Value]` |
| Fraud Recovery Rate | 0.5 to 1.0, step 0.05 | 0.80 | `[Fraud Recovery Rate Value]` |
| Retention Contact Cost (CAD) | 5 to 100, step 5 | 25 | `[Contact Cost Value]` |
| Retention Save Rate | 0.05 to 0.50, step 0.05 | 0.20 | `[Save Rate Value]` |

Power BI auto-creates `<Parameter> Value` measures that wrap `SELECTEDVALUE`. Use those names below.

---

## 5. DAX measures

Create a blank table called `_Measures` (Enter Data) and store every measure there. Use display folders: `Fraud`, `Churn`, `Time Intelligence`, `UI`.

### 5.1 Fraud measures

```DAX
Total Claims = COUNTROWS ( FactClaims )

Total Claim Amount = SUM ( FactClaims[claim_amount] )

Avg Claim Amount = DIVIDE ( [Total Claim Amount], [Total Claims] )

Confirmed Fraud Claims =
CALCULATE ( COUNTROWS ( FactClaims ), FactClaims[is_fraud] = 1 )

Fraud Rate % = DIVIDE ( [Confirmed Fraud Claims], [Total Claims] )

Fraud Dollars =
CALCULATE ( [Total Claim Amount], FactClaims[is_fraud] = 1 )

Fraud Dollar Share % = DIVIDE ( [Fraud Dollars], [Total Claim Amount] )

High Risk Flagged =
CALCULATE ( COUNTROWS ( FactClaims ), FactClaims[risk_tier] = "High" )

High Risk Exposure $ =
CALCULATE ( [Total Claim Amount], FactClaims[risk_tier] = "High" )

Flag Precision % =
DIVIDE (
    CALCULATE ( COUNTROWS ( FactClaims ), FactClaims[risk_tier] = "High", FactClaims[is_fraud] = 1 ),
    [High Risk Flagged]
)

Fraud Recall (Caught) % =
DIVIDE (
    CALCULATE ( COUNTROWS ( FactClaims ), FactClaims[risk_tier] = "High", FactClaims[is_fraud] = 1 ),
    [Confirmed Fraud Claims]
)

Fraud Lift (x) = DIVIDE ( [Flag Precision %], [Fraud Rate %] )

Investigation Cost $ = [High Risk Flagged] * [Cost per Investigation Value]

Estimated Net Savings $ =
[Fraud Recovery Rate Value]
    * CALCULATE ( [Total Claim Amount], FactClaims[risk_tier] = "High", FactClaims[is_fraud] = 1 )
    - [Investigation Cost $]

Repeat Claimants =
VAR PerCustomer =
    ADDCOLUMNS (
        VALUES ( FactClaims[customer_id] ),
        "@n", CALCULATE ( COUNTROWS ( FactClaims ) )
    )
RETURN COUNTROWS ( FILTER ( PerCustomer, [@n] >= 3 ) )

Shop Fraud Rank =
RANKX ( ALLSELECTED ( DimShop[repair_shop_id] ), [Fraud Rate %], , DESC, DENSE )
```

### 5.2 Churn measures

```DAX
Policies Up for Renewal = COUNTROWS ( FactPolicy )

Churned Policies = SUM ( FactPolicy[churned] )

Churn Rate % = DIVIDE ( [Churned Policies], [Policies Up for Renewal] )

Retention Rate % = 1 - [Churn Rate %]

Total Premium = SUM ( FactPolicy[annual_premium] )

Premium Lost $ =
SUMX ( FactPolicy, FactPolicy[annual_premium] * FactPolicy[churned] )

Premium Lost % = DIVIDE ( [Premium Lost $], [Total Premium] )

Predicted Premium at Risk $ =
SUMX ( FactPolicy, FactPolicy[annual_premium] * FactPolicy[churn_probability] )

Avg Churn Probability = AVERAGE ( FactPolicy[churn_probability] )

High Risk Policies (Top 20%) =
CALCULATE ( COUNTROWS ( FactPolicy ), FactPolicy[risk_decile] <= 2 )

Churn Capture % (Top 20%) =
DIVIDE (
    CALCULATE ( [Churned Policies], FactPolicy[risk_decile] <= 2 ),
    [Churned Policies]
)

Retention Campaign Cost $ = [High Risk Policies (Top 20%)] * [Contact Cost Value]

Retention Saved Premium $ =
[Save Rate Value]
    * CALCULATE ( [Premium Lost $], FactPolicy[risk_decile] <= 2 )

Retention Campaign ROI (x) =
DIVIDE ( [Retention Saved Premium $] - [Retention Campaign Cost $], [Retention Campaign Cost $] )

Price Squeeze Churn % =
CALCULATE ( [Churn Rate %], FactPolicy[Price Squeeze] = "Price squeeze" )

Churn Uplift vs Others (pts) =
( [Price Squeeze Churn %]
  - CALCULATE ( [Churn Rate %], FactPolicy[Price Squeeze] = "Other" ) ) * 100

Multi-Policy Churn % =
CALCULATE (
    [Churn Rate %],
    FILTER ( VALUES ( FactPolicy[customer_id] ),
             CALCULATE ( COUNTROWS ( FactPolicy ), ALLEXCEPT ( FactPolicy, FactPolicy[customer_id] ) ) > 1 )
)
```

### 5.3 Time intelligence

```DAX
Fraud Rate % PY =
CALCULATE ( [Fraud Rate %], SAMEPERIODLASTYEAR ( DimDate[Date] ) )

Fraud Rate YoY (pts) = ( [Fraud Rate %] - [Fraud Rate % PY] ) * 100

Churn Rate % PY =
CALCULATE ( [Churn Rate %], SAMEPERIODLASTYEAR ( DimDate[Date] ) )

Churn YoY (pts) = ( [Churn Rate %] - [Churn Rate % PY] ) * 100

Claim Amount YTD =
TOTALYTD ( [Total Claim Amount], DimDate[Date] )

Fraud Rate 3M Rolling % =
VAR _end = MAX ( DimDate[Date] )
VAR _win = DATESINPERIOD ( DimDate[Date], _end, -3, MONTH )
RETURN
    CALCULATE ( [Fraud Rate %], _win )
```

### 5.4 UI helpers

```DAX
Fraud Rate Colour =
SWITCH ( TRUE (),
    [Fraud Rate %] >= 0.06, "#C0392B",
    [Fraud Rate %] >= 0.04, "#E67E22",
    "#27AE60" )

Dynamic Title Fraud =
"Fraud rate: " & FORMAT ( [Fraud Rate %], "0.0%" ) &
" | High-risk flagged: " & FORMAT ( [High Risk Flagged], "#,0" )

Top Churn Reason =
VAR t =
    TOPN ( 1,
        SUMMARIZE ( FactPolicy, FactPolicy[reason_1], "@n", COUNTROWS ( FactPolicy ) ),
        [@n], DESC )
RETURN MAXX ( t, FactPolicy[reason_1] )
```

Use `Fraud Rate Colour` via Conditional formatting > Format by > Field value.

---

## 6. Page layout (16:9, 1280 x 720)

Palette: Navy `#0B2545`, Blue `#2F6DB5`, Teal `#13A89E`, Amber `#E67E22`, Red `#C0392B`, Light grey bg `#F4F6F8`. Font: Segoe UI. Left slicer rail (180 px), top KPI strip, content grid below.

### Page 1: Executive Overview

```
+--------------------------------------------------------------------------+
| Title bar + Language toggle (EN/FR bookmark)         Slicers: Year | City  |
+--------------------------------------------------------------------------+
| KPI: Claims | KPI: Fraud Rate % | KPI: Fraud $ | KPI: Churn % | KPI: Premium Lost $ |
+------------------------------------+-------------------------------------+
| Line: Fraud Rate % by Year-Month   | Line: Churn Rate % by Year-Month    |
| (+ 3M rolling, YoY card)           | (+ YoY card)                        |
+------------------------------------+-------------------------------------+
| Bar: Net savings potential by tier | Bar: Premium at risk by product     |
+------------------------------------+-------------------------------------+
```

### Page 2: Fraud Investigation Workbench

```
| Slicers: Claim Type | Risk Tier | Shop | Amount range                        |
| KPI: High-risk flagged | Precision % | Recall % | Lift x | Net savings $     |
| Table (drill-through target): claim_id, customer, amount, probability,       |
|   anomaly_score, risk_tier (conditional data bars), status                   |
| Bar: Top 10 shops by Fraud Rate % (Shop Fraud Rank <= 10) | Map: city bubbles|
| Matrix: policy-age bucket x report delay -> Fraud Rate %                      |
```

Add a **drill-through** page "Claim Detail" with the SHAP waterfall image (`reports/figures/fraud_shap_waterfall_top_claim.png`) for the story, and note that in production a per-claim SHAP image would be generated by the scoring service.

### Page 3: Churn and Retention

```
| Slicers: Product | Channel | Age Band | Tenure Band | Price Squeeze         |
| KPI: Churn % | Predicted premium at risk | Capture % top 20% | Campaign ROI x |
| Decile bar: actual churn by risk_decile (reference line = base rate)         |
| Scatter: premium_increase_pct (x) vs competitor_quote_diff_pct (y), colour = churn_probability |
| Bar: churn % by channel | Bar: churn % by Tenure Band | Donut: Top reason_1 |
| Table: top 50 policies to call (policy, premium, probability, reason_1..3)    |
```

### Page 4: Model Performance and Explainability

Images: `fraud_roc_pr.png`, `fraud_shap_summary.png`, `churn_roc_deciles.png`, `churn_shap_summary.png`. Text boxes with plain-language reading guides ("Red dots on the right mean a high feature value pushes the risk up"). Add a "Limitations" text box (synthetic data, in-sample scoring flagged by `dataset_split`).

### Interactivity checklist

- Bookmarks: "EN" / "FR" (swap text boxes and titles with a disconnected `Language` table and `SWITCH` measures).
- Sync slicers across pages 1 to 3 (View > Sync slicers).
- Tooltip page for Page 3 scatter showing reason codes.
- Row-level security idea: role `SIU_Manager` sees all, role `Branch_Manager` filtered by `DimCustomer[city]`.
- Performance: Import mode, hide technical columns, disable auto date/time, check with Performance Analyzer.

### Publish for recruiters

Power BI "Publish to web" exposes data publicly: acceptable here **only because the data is 100% synthetic**. Also export 3 to 4 PNG screenshots and a 60-second screen recording for the portfolio site.
