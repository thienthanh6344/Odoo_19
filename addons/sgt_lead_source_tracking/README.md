# SGT Lead Source Tracking (`sgt_lead_source_tracking`) – Advanced Enterprise Version

Enterprise Multi-Channel Lead Source Tracking, Marketing Campaign ROI, CAC Analytics, Performance Scoring, Automated Anomaly Alerts & Interactive OWL Manager Dashboard for Odoo 19.

---

## 1. Module Overview

`sgt_lead_source_tracking` is a standalone, enterprise-grade Odoo 19 module designed to help sales and marketing leadership track, evaluate, score, and optimize acquisition performance across all omni-channel funnels:
- **Social Media:** Facebook Ads, TikTok Ads, LinkedIn Campaigns
- **Inbound & Digital:** Corporate Website, Organic SEO, Google Search Ads
- **Events & Exhibitions:** Industry Expos, Roadshows, Technical Seminars
- **Integrated Platforms:** HubSpot CRM Sync, External Webhooks
- **Organic & Word-of-Mouth:** Customer Referrals, B2B Partner Networks, Direct Walk-ins

The module provides full end-to-end traceability:
$$\text{Source} \longrightarrow \text{Campaign} \longrightarrow \text{Lead} \longrightarrow \text{Won Deal} \longrightarrow \text{Revenue} \longrightarrow \text{Analytics (CAC, ROI, Score, Ranking)}$$

It seamlessly integrates with Odoo's native CRM (`crm.lead`) and UTM framework (`utm.source`, `utm.campaign`, `utm.medium`) without modifying core workflow or existing custom modules (Task 23, Task 24, Task 25 Sales KPI, Task 26 Sales Commission).

---

## 2. 10 Advanced Enterprise Capabilities

### 1. Source Performance Score (0 – 100)
A multi-factor mathematical scoring model that normalizes and weights core acquisition metrics:
- **Conversion Rate (30% weight):** Benchmarked against high-performance threshold (30%).
- **Closed Revenue (30% weight):** Benchmarked against corporate revenue threshold (500M VND).
- **ROI Return (25% weight):** Benchmarked against high ROI target (300%).
- **CAC Efficiency (15% weight):** Inverse scale penalized for excessive acquisition costs (> 20M VND).
- **Rating Classes:**
  - `Excellent`: Score $\ge 80$
  - `Good`: Score $60 - 79.9$
  - `Average`: Score $40 - 59.9$
  - `Poor`: Score $< 40$

### 2. Multi-Criteria Source Ranking
Dynamic ranking engine allowing leadership to sort channels by:
- Overall Performance Score (Default)
- Closed Revenue
- Won Deals
- Conversion Rate (%)
- ROI (%)
- Lowest CAC (VND)
- Lead Volume

### 3. Rule-Based Strategic Recommendation Engine
Heuristic recommendation system that analyzes live funnel and cost figures:
- `High ROI Channel`: Highlights channels with ROI $\ge 300\%$ and recommends increasing ad spend.
- `Low Conversion Warning`: Warns when conversion is $< 10\%$ for high-volume channels and suggests landing page / sales pitch audits.
- `Top Revenue Pillar`: Flags channels generating $\ge 400\text{M VND}$ in revenue as foundational pillars.
- `Negative ROI Campaign`: Alerts on loss-making campaigns (ROI $< 0\%$) and suggests immediate pause or renegotiation.
- `Budget Exceeded Warning`: Alerts on ad campaigns that have depleted $100\%$ or more of their budget.
- `CAC Surge Alert`: Alerts when current month's CAC has surged by $+20\%$ or more over last month.

### 4. Month-to-Month (MoM) Performance Comparison
Automated comparison comparing the Current Month vs. Previous Month across all 8 metrics (Leads, Won, Revenue, Conversion, Cost, CAC, ROI, Score):
- Computes percentage change $\Delta\%$ safely with zero-division protection.
- Trend classification: `up`, `down`, `flat`.
- Semantic sentiment: `positive`, `negative`, `neutral` (e.g., lower CAC is positive; higher revenue is positive).

### 5. Interactive Hierarchical Drill-Down
A multi-tier drill-down explorer:
$$\text{Source} \longrightarrow \text{Campaign} \longrightarrow \text{Sales Team} \longrightarrow \text{Salesperson} \longrightarrow \text{Leads}$$
Clicking any lead in the hierarchy directly opens the native Odoo `crm.lead` form view.

### 6. 4-Stage Lead Pipeline Funnel
Visualizes lead drop-off and conversion progression:
1. **Total Leads (Stage 1):** 100% baseline of all acquired leads.
2. **Qualified Leads (Stage 2):** Leads with probability $\ge 20\%$ or advanced stage.
3. **Opportunity Stage (Stage 3):** Leads in proposal / proposition phase ($\ge 50\%$).
4. **Won Deals (Stage 4):** Final converted deals (`is_won` or 100% probability).

### 7. Automated Anomaly Alerts (`sgt.lead.source.alert`)
Independent alert tracking model with scheduled background cron evaluation (`ir.cron` running every 6 hours):
- Low Conversion Alert ($< 10\%$).
- Negative ROI Alert ($< 0\%$).
- Budget Warning Alert ($\ge 80\%$).
- Budget Exceeded Alert ($> 100\%$).
- MoM CAC Surge Alert ($> +20\%$).
- Built-in deduplication key (`dedup_key`) prevents table spamming.

### 8. Campaign Goals & Targets (`sgt.campaign.goal`)
Target vs. Actual tracking for:
- Target Leads (`target_leads`)
- Target Won Deals (`target_won`)
- Target Revenue (`target_revenue`)
- Target ROI (`target_roi`)
- Real-time achievement percentages (`lead_achievement`, `won_achievement`, `revenue_achievement`, `roi_achievement`).

### 9. Comprehensive Budget Management
Integrated campaign budget controls:
- `budget`: Allocated marketing budget.
- `campaign_cost`: Actual money spent.
- `remaining_budget`: Stored computed field (`budget - campaign_cost`).
- `budget_usage`: Stored percentage (`campaign_cost / budget * 100`).
- `budget_status`: Stored status (`under`, `near` $\ge 80\%$, `over` $> 100\%$).

### 10. Direct CSV / Excel Data Export
One-click export (`action_export_csv_data`) that compiles:
- Organizational KPI Summary.
- Source Ranking & Scorecard.
- Detailed Campaign Performance Breakdown.
- Returns a UTF-8 BOM CSV encoded in base64 ready for immediate Excel / Sheets import.

---

## 3. CRM Navigation Integration

All tracking menus are integrated directly inside the standard **CRM App** navbar (`crm.crm_menu_root`) at position sequence 2:

```text
CRM (crm_menu_root)
├── Sales (crm_menu_sales)
├── Lead Source Tracking (menu_sgt_lead_source_root - sequence 2)
│   ├── Executive Dashboard
│   ├── Lead Sources
│   ├── Marketing Campaigns
│   ├── Source Analysis (Ranking & Funnel)
│   ├── Performance Alerts
│   └── Campaign Goals
├── Leads (crm_menu_leads)
├── Pipeline (crm_menu_pipeline)
├── Reporting (crm_menu_report)
│   └── Lead Source Analysis (SQL Pivot & Graph)
└── Configuration (crm_menu_config)
    ├── Lead Sources
    └── Marketing Campaigns
```

---

## 4. Benchmark Demonstration Data (Section 27)

Clicking **Generate Demo Data** on the dashboard or running `action_generate_demo_data()` creates realistic enterprise data:

| Channel / Campaign | Leads | Won Deals | Conversion Rate | Revenue (VND) | Cost (VND) | Budget (VND) | CAC (VND) | ROI (%) | Performance Score |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Website (SEO & Inbound)** | 150 | 35 | 23.33% | 800,000,000 | 100,000,000 | 100,000,000 | 2,857,143 | 700.0% | **96.2 (Excellent)** |
| **Event (Expo 2026)** | 50 | 15 | 30.00% | 400,000,000 | 50,000,000 | 60,000,000 | 3,333,333 | 700.0% | **86.8 (Excellent)** |
| **Facebook (Ads Q4)** | 120 | 20 | 16.67% | 500,000,000 | 100,000,000 | 120,000,000 | 5,000,000 | 400.0% | **73.5 (Good)** |
| **TikTok (Viral Video)** | 100 | 8 | 8.00% | 150,000,000 | 80,000,000 | 70,000,000 *(Over)* | 10,000,000 | 87.5% | **34.3 (Poor)** |

---

## 5. Mathematical Formulations

### Conversion Rate
$$\text{Conversion Rate} = \begin{cases} \dfrac{\text{Won Deals}}{\text{Total Leads}} \times 100 & \text{if Total Leads} > 0 \\ 0\% & \text{if Total Leads} = 0 \end{cases}$$

### CAC (Customer Acquisition Cost)
$$\text{CAC} = \begin{cases} \dfrac{\text{Campaign Cost}}{\text{Won Deals}} & \text{if Won Deals} > 0 \\ 0 & \text{if Won Deals} = 0 \end{cases}$$

### ROI (Return on Investment)
$$\text{ROI} = \begin{cases} \dfrac{\text{Revenue} - \text{Campaign Cost}}{\text{Campaign Cost}} \times 100 & \text{if Campaign Cost} > 0 \\ 0\% & \text{if Campaign Cost} = 0 \end{cases}$$

### Budget Usage
$$\text{Budget Usage (\%)} = \begin{cases} \dfrac{\text{Campaign Cost}}{\text{Budget}} \times 100 & \text{if Budget} > 0 \\ 0\% & \text{if Budget} = 0 \end{cases}$$

---

## 6. Comprehensive Test Suite (25 Tests)

All 25 automated test cases are implemented in `tests/test_lead_source.py` and validated via both Odoo CLI test runner and external XML-RPC verification script (`demo_task27.py`):

1. `test_01_create_lead_with_source_facebook`: Lead creation and source name synchronization.
2. `test_02_create_campaign_and_input_cost`: Campaign creation with cost and budget fields.
3. `test_03_calculate_total_leads`: Aggregation of total leads per source / campaign.
4. `test_04_calculate_won_deals`: Accuracy of won deals identification.
5. `test_05_calculate_conversion_rate`: Mathematical validation of conversion percentage.
6. `test_06_calculate_revenue`: Summation of closed won deal revenue.
7. `test_07_calculate_cac`: Customer Acquisition Cost computation.
8. `test_08_calculate_roi`: Return on Investment computation.
9. `test_09_campaign_cost_zero_no_error`: Zero division safety when campaign cost is 0.
10. `test_10_won_zero_no_error`: Zero division safety when won deals count is 0.
11. `test_11_filter_by_date_works`: Dashboard date range filtering.
12. `test_12_filter_by_salesperson_works`: Salesperson domain filtering.
13. `test_13_filter_by_source_works`: Specific lead source filtering.
14. `test_14_do_not_double_count_campaign_cost`: Campaign cost is aggregated strictly once per campaign, never multiplied across leads.
15. `test_15_check_sales_user_vs_manager_permissions`: ACL permissions for User vs Manager.
16. `test_16_budget_management_and_usage`: Remaining budget, usage percentage, and status calculation.
17. `test_17_campaign_goals_and_achievements`: Target vs Actual tracking and achievement percentages.
18. `test_18_source_performance_score_and_rating`: Composite score (0-100) and rating tiers.
19. `test_19_source_ranking_engine`: Dynamic multi-criteria sorting of lead sources.
20. `test_20_recommendation_engine`: Heuristic business recommendation generation.
21. `test_21_month_to_month_comparison`: Period comparison with trend analysis and ZeroDivision safety.
22. `test_22_lead_funnel_generation`: 4-stage funnel pipeline calculations.
23. `test_23_automated_alerts_evaluation_and_deduplication`: Cron alert evaluation, deduplication, and deactivation.
24. `test_24_drilldown_tree_generation`: Multi-level hierarchical drill-down structure.
25. `test_25_export_csv_data`: CSV report generation with base64 payload.

### Test Execution Commands

```bash
# 1. Native Odoo CLI Test Runner
odoo -d odoo_01 --test-tags=/sgt_lead_source_tracking --stop-after-init

# 2. Standalone Verification Script via XML-RPC
python3 /tmp/demo_task27.py
```

Result: **25 / 25 Passed (0 Failures, 0 Errors, 100% Pass Rate)**.

---

## 7. Compatibility Audit Confirmations

- **Odoo Version:** Odoo 19.0 Community / Enterprise.
- **Task 23 (HRM CV Scan):** Fully compatible, zero interference.
- **Task 24 (Attendance Check):** Fully compatible, zero interference.
- **Task 25 (Sales KPI):** Preserved untouched.
- **Task 26 (Sales Commission):** Preserved untouched.
- **CRM Standard Workflow:** Stages, Won/Lost status, opportunity workflows operate with standard Odoo logic without automated mutations.
- **Database Safety:** Zero dropping of tables, zero data resets, zero deletion of existing leads or sale orders.
