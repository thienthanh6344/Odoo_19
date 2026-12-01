# SGT Sales KPI Addon (Task 25)

Enterprise Sales Performance & KPI Management Addon for **SaigonTrade (SGT)** on Odoo 19.

---

## 1. Overview

The **SGT Sales KPI** addon (`sgt_sales_kpi`) provides a comprehensive sales performance and monthly target tracking solution for sales representatives and management. 

It automates the collection of revenue from confirmed Sales Orders, measures won deals and pipeline conversion from CRM Opportunities, projects month-end revenue with dynamic calendar-based forecasting, dynamically ranks salespeople, and visualizes company-wide performance on an interactive OWL Sales KPI Dashboard.

---

## 2. Features

- **Monthly KPI Management**: Configure targets per salesperson per calendar month with unique constraint enforcement preventing duplicates.
- **Automated Actual Revenue**: Aggregates revenue strictly from confirmed Sales Orders (`state = 'sale'`). Excludes draft quotations, sent quotations, and cancelled orders.
- **Automated Won Deals & Conversion Rate**: Tracks won opportunities (`stage_id.is_won = True`) and calculates conversion rate (`Won Deals / Total Opportunities * 100`).
- **Revenue & Deal Achievement**: Real-time percentage progress of actual vs target revenue and deals.
- **Calendar-Aware Forecast**: Dynamically calculates projected month-end revenue using actual progress and total days in the month (handles 28/29/30/31-day months, start/end of month, and past/future months without hardcoded 30 days).
- **Sales Performance Ranking**: Automatic dynamic leaderboard sorting sales representatives by achievement and revenue.
- **KPI Status & Alerts**: Visual indicator badges:
  - 🟢 **Achieved**: Revenue Achievement $\ge$ 100%.
  - 🔵 **On Track**: Projected month-end achievement $\ge$ 100%.
  - ⚠️ **Warning**: In-progress month with actual revenue/forecast behind target pace.
  - 🔴 **Failed**: Closed month that concluded below 100% target.
  - ⚪ **Draft**: No target configured ($0$).
- **Multi-Dimensional Views**: List View with status badges and progress bars, Form View with organized tabs, Pivot View for multi-dimensional revenue/deal matrix analysis, and Search Filters.
- **Executive OWL Dashboard**: Built with Odoo 19 OWL framework, Chart.js Target vs Actual comparisons, KPI summary cards, Ranking leaderboard, and real-time alerts.
- **Enterprise Security**: Role-based access control with `Sales User` (Own Documents Only) and `Sales Manager` (All Documents) enforced at the ORM record rule level.

---

## 3. Architecture

```text
    ┌──────────────────────┐           ┌──────────────────────┐
    │     sale.order       │           │       crm.lead       │
    │   (state == 'sale')  │           │ (stage_id.is_won==1) │
    └──────────┬───────────┘           └──────────┬───────────┘
               │                                  │
               ▼                                  ▼
      [Actual Revenue]                    [Won Deals & Opps]
               │                                  │
               └──────────────┬───────────────────┘
                              │
                              ▼
                   ┌──────────────────────┐
                   │    sgt.sales.kpi     │
                   │ (salesperson + month)│
                   └──────────┬───────────┘
                              │
         ┌────────────────────┼────────────────────┐
         │                    │                    │
         ▼                    ▼                    ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│ Achievement &   │  │ Forecast Revenue│  │  Sales Ranking  │
│ Status Engine   │  │  Engine (Days)  │  │   Leaderboard   │
└────────┬────────┘  └────────┬────────┘  └────────┬────────┘
         │                    │                    │
         └────────────────────┼────────────────────┘
                              │
                              ▼
                   ┌──────────────────────┐
                   │   OWL KPI Dashboard  │
                   │ (Cards/Chart/Alerts) │
                   └──────────────────────┘
```

---

## 4. Installation

1. Copy the `sgt_sales_kpi` module into your Odoo addons directory:
   ```bash
   # Source directory
   addons/sgt_sales_kpi
   ```
2. Update the addon list and install in Odoo:
   - Go to **Apps** -> Click **Update Apps List**.
   - Search for `SGT Sales KPI` or `sgt_sales_kpi`.
   - Click **Install** / **Upgrade**.
3. Via Docker / CLI:
   ```bash
   docker exec odoo19_01-odoo-1 odoo -c /etc/odoo/odoo.conf --db_host=db --db_port=5432 -r odoo -w Db01_ThayBangMatKhauMoi123 -d odoo_01 -u sgt_sales_kpi --stop-after-init --http-port=8068
   ```

---

## 5. Configuration

1. Log in as an administrator or Sales Manager.
2. Navigate to: **Sales KPI** -> **Configuration** -> **Monthly Targets**.
3. Click **New** to assign a target:
   - **Salesperson**: Select sales representative (e.g. *Nguyễn Văn A*).
   - **Month**: Select the month (e.g. *10/01/2026*).
   - **Target Revenue**: Enter target monetary amount (e.g. *500,000,000 VND*).
   - **Target Deals**: Enter target count of won deals (e.g. *5*).
4. Click **Save**.
5. All actual metrics (`Actual Revenue`, `Won Deals`, `Conversion Rate`, `Forecast`, `Ranking`) are automatically computed.

---

## 6. KPI Formulas & Business Logic

| Metric | Formula | Edge Cases Handled |
|---|---|---|
| **Actual Revenue** | $\sum \text{sale.order.amount\_total}$ where `user_id = salesperson`, `state = 'sale'`, and `start_date <= date_order <= end_date` | Quotations (`draft`, `sent`) and Cancelled (`cancel`) are excluded. |
| **Won Deals** | $\text{Count}(\text{crm.lead})$ where `user_id = salesperson` and `stage_id.is_won = True` within month range | Uses `date_closed` (or `create_date` fallback). No hardcoded stage IDs. |
| **Total Opportunities** | $\max(\text{Count}(\text{crm.lead in month}), \text{Won Deals})$ | Ensures valid base for conversion calculation. |
| **Conversion Rate** | $\frac{\text{Won Deals}}{\text{Total Opportunities}} \times 100\%$ | If `Total Opportunities = 0`, returns $0.0\%$ (zero division protected). |
| **Revenue Achievement** | $\frac{\text{Actual Revenue}}{\text{Target Revenue}} \times 100\%$ | If `Target Revenue = 0`, returns $0.0\%$. |
| **Deal Achievement** | $\frac{\text{Won Deals}}{\text{Target Deals}} \times 100\%$ | If `Target Deals = 0`, returns $0.0\%$. |
| **Forecast Revenue** | Current Month: $\frac{\text{Actual Revenue}}{\text{Elapsed Days}} \times \text{Total Days in Month}$<br>Past Month: $\text{Actual Revenue}$<br>Future Month: $0.0$ | Uses `calendar.monthrange(year, month)` to determine true days ($28, 29, 30, 31$). Day 1 and Month-End handled without division by zero. |
| **Forecast Achievement** | $\frac{\text{Forecast Revenue}}{\text{Target Revenue}} \times 100\%$ | If `Target Revenue = 0`, returns $0.0\%$. |
| **Ranking** | Ranked descending by `revenue_achievement` then `actual_revenue` among all salespeople in the same month | Rank 1 is top performer, Rank 2, 3 follow. |

---

## 7. Security & Permissions

Security is strictly enforced via Odoo Access Control Lists (`ir.model.access.csv`) and Record Rules (`ir.rule`):

### Sales User (`sgt_sales_kpi.group_sales_kpi_user`)
- **Read**: Only their own KPI records (`domain: [('salesperson_id', '=', user.id)]`).
- **Create/Write/Delete**: Denied.
- **Dashboard**: Filters automatically to display only their own performance metrics and individual notifications.

### Sales Manager (`sgt_sales_kpi.group_sales_kpi_manager`)
- **Read/Create/Write/Delete**: Full access across all KPI records (`domain: [(1, '=', 1)]`).
- **Dashboard**: Company-wide executive overview, salesperson filter dropdown, full target vs actual comparison chart, and complete ranking leaderboard.

---

## 8. Automated Testing

Run the automated test suite verifying all 12 test specifications:
```bash
docker exec odoo19_01-odoo-1 odoo -c /etc/odoo/odoo.conf --db_host=db --db_port=5432 -r odoo -w Db01_ThayBangMatKhauMoi123 -d odoo_01 --http-port=8068 --test-enable --stop-after-init --test-tags /sgt_sales_kpi
```

Or execute the Python test & verification runner:
```bash
py demo_task25.py
```
