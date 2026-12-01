# -*- coding: utf-8 -*-
"""
Extension for res.partner model to support Contact Match Making & Recommendations (Task 19 & 20).
Provides smart buttons, matchmaking profile fields, and Find Matching Companies action.
"""

from odoo import _, api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    # Task 19 Pairwise Match Counter
    match_count = fields.Integer(
        string="Matches",
        compute="_compute_match_count",
        help="Number of pairwise comparisons involving this contact",
    )

    # Task 20 Matchmaking Profile Fields
    x_type_contact = fields.Selection(
        [
            ("buyer", "Buyer"),
            ("seller", "Seller"),
            ("both", "Buyer & Seller (Flexible)"),
        ],
        string="Contact Role / Type",
        help="Business matchmaking role: Buyer, Seller, or Both",
        index=True,
    )
    x_product_category = fields.Char(
        string="Product Category",
        help="Comma-separated product categories (e.g. Electronics, Software)",
        index=True,
    )
    x_product_details = fields.Text(
        string="Product Details",
        help="Detailed product specifications, catalogue, or capabilities for matchmaking",
    )
    x_event = fields.Char(
        string="Participating Events",
        help="Trade fairs, expos, conferences (e.g. Vietnam Expo 2026, Saigon Tech Fair)",
        index=True,
    )
    x_fb_industry = fields.Char(
        string="FB Industry",
        help="Industry classification or category tag",
        index=True,
    )

    def _compute_match_count(self):
        MatchModel = self.env["sgt.contact.match"]
        for partner in self:
            if not partner.id:
                partner.match_count = 0
                continue
            partner.match_count = MatchModel.search_count([
                "|",
                ("contact_a_id", "=", partner.id),
                ("contact_b_id", "=", partner.id),
            ])

    def action_view_matches(self):
        """Open pairwise match records involving this contact (Task 19)."""
        self.ensure_one()
        return {
            "name": _("Match Contacts (%s)") % self.name,
            "type": "ir.actions.act_window",
            "res_model": "sgt.contact.match",
            "view_mode": "list,form,graph",
            "domain": [
                "|",
                ("contact_a_id", "=", self.id),
                ("contact_b_id", "=", self.id),
            ],
            "context": {
                "default_contact_a_id": self.id,
            },
        }

    def action_start_match_making(self):
        """Open the Pairwise Match Making wizard pre-filling this contact as Contact A (Task 19)."""
        self.ensure_one()
        wizard = self.env["sgt.contact.match.wizard"].create({
            "contact_a_id": self.id,
        })
        return {
            "name": _("Contact Match Making"),
            "type": "ir.actions.act_window",
            "res_model": "sgt.contact.match.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }

    def action_find_matching_companies(self):
        """
        Task 20: Matchmaking Recommendation Action.
        Analyzes this contact's profile and proposes TOP 10 matching companies/contacts.
        """
        self.ensure_one()
        wizard = self.env["sgt.matchmaking.recommendation.wizard"].create({
            "source_partner_id": self.id,
            "limit": 10,
            "min_score": 0.0,
        })
        # Calculate recommendations right away
        wizard.action_calculate_recommendations()

        return {
            "name": _("Find Matching Companies for %s") % self.name,
            "type": "ir.actions.act_window",
            "res_model": "sgt.matchmaking.recommendation.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
            "context": {"dialog_size": "extra-large"},
        }
