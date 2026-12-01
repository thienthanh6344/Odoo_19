# -*- coding: utf-8 -*-
{
    "name": "SGT Sales Commission",
    "version": "19.0.1.0.0",
    "category": "Sales/Commission",
    "summary": "Automated Sales Commission Calculation for CRM Deals & Paid Invoices with Tiered Rules Engine (Task 26)",
    "description": """
SGT Sales Commission Addon
==========================
Enterprise Sales Commission & Incentive Management Addon for SaigonTrade (SGT):
- Dynamic Commission Rule Engine supporting Revenue Tiers, Product-specific rates, and Sales Team overrides.
- Multi-Level Rule Priority Engine: (1) Product + Team + Revenue Tier, (2) Product + Revenue Tier, (3) Team + Revenue Tier, (4) Revenue Tier, (5) Default Rule.
- Automatic Commission Generation from Won Deals in CRM (crm.lead).
- Automatic Commission Generation from Paid Invoices in Accounting (account.move).
- Strict Duplicate Prevention with Database & ORM unique constraint on duplicate_key.
- Financial Workflow: Draft -> Approved -> Paid (with audit timestamps & approvers).
- Accurate Currency Rounding compliant with company currency standards.
- Role-based Access Control: Sales User (view own), Sales Manager (full access & rules), Accounting (view & mark paid).
- Comprehensive UI Views: List with status badges, Form with lifecycle actions, Pivot analysis, Graph breakdown, and Search filters.
- Seamless Integration with Sales, CRM, and Invoicing menus.
    """,
    "author": "SaigonTrade / Antigravity Team",
    "license": "LGPL-3",
    "depends": [
        "base",
        "crm",
        "sale",
        "account",
        "web",
    ],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/commission_sequence.xml",
        "views/commission_rule_views.xml",
        "views/commission_views.xml",
        "views/commission_menus.xml",
        "demo/commission_demo.xml",
    ],
    "demo": [
        "demo/commission_demo.xml",
    ],
    "application": True,
    "installable": True,
    "auto_install": False,
}
