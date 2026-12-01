# -*- coding: utf-8 -*-
import logging
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class SgtLeadScoringRule(models.Model):
    _name = "sgt.lead.scoring.rule"
    _description = "SGT Lead Scoring Rule"
    _order = "sequence, id"

    name = fields.Char(string="Rule Name", required=True, index=True)
    active = fields.Boolean(string="Active", default=True)
    rule_type = fields.Selection([
        ("source", "Lead Source"),
        ("country", "Country"),
        ("industry", "Industry"),
        ("interest", "Interest Level"),
        ("activity", "Activity Count"),
        ("interaction", "Interaction / Message"),
    ], string="Rule Type", required=True, index=True)

    operator = fields.Selection([
        ("=", "Equals (=)"),
        ("!=", "Not Equals (!=)"),
        ("contains", "Contains"),
        (">=", "Greater or Equal (>=)"),
        ("<=", "Less or Equal (<=)"),
        (">", "Greater Than (>)"),
        ("<", "Less Than (<)"),
        ("in", "In / Matches Any (comma-separated)"),
    ], string="Operator", default="=", required=True)

    value = fields.Char(string="Value to Match", required=True, help="Target value, condition string, or numeric threshold.")
    score = fields.Float(string="Score Impact", default=0.0, required=True, help="Points added or deducted when rule condition is met.")
    sequence = fields.Integer(string="Sequence", default=10)
    description = fields.Text(string="Description / Rationale")

    # Helper fields for interactive Admin UI
    source_id = fields.Many2one("utm.source", string="Source Helper")
    country_id = fields.Many2one("res.country", string="Country Helper")
    industry_id = fields.Many2one("res.partner.industry", string="Industry Helper")
    interest_level = fields.Selection([
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("very_high", "Very High"),
    ], string="Interest Level Helper")

    @api.onchange("source_id")
    def _onchange_source_id(self):
        if self.source_id and self.rule_type == "source":
            self.value = self.source_id.name
            if not self.name or self.name.startswith("New"):
                self.name = f"{self.source_id.name} Source"

    @api.onchange("country_id")
    def _onchange_country_id(self):
        if self.country_id and self.rule_type == "country":
            self.value = self.country_id.name
            if not self.name or self.name.startswith("New"):
                self.name = f"{self.country_id.name} Country"

    @api.onchange("industry_id")
    def _onchange_industry_id(self):
        if self.industry_id and self.rule_type == "industry":
            self.value = self.industry_id.name
            if not self.name or self.name.startswith("New"):
                self.name = f"{self.industry_id.name} Industry"

    @api.onchange("interest_level")
    def _onchange_interest_level(self):
        if self.interest_level and self.rule_type == "interest":
            self.value = self.interest_level
            labels = {"low": "Low Interest", "medium": "Medium Interest", "high": "High Interest", "very_high": "Very High Interest"}
            if not self.name or self.name.startswith("New"):
                self.name = labels.get(self.interest_level, "Interest")

    def evaluate(self, target_val):
        """
        Evaluate if this rule matches the given target value.
        target_val can be str, int, float, or None.
        Returns Boolean.
        """
        self.ensure_one()
        rule_val_str = (self.value or "").strip()
        op = self.operator

        # 1. Numeric evaluation for numeric operators or count types
        if op in (">=", "<=", ">", "<"):
            try:
                t_num = float(target_val or 0)
                r_num = float(rule_val_str)
                if op == ">=":
                    return t_num >= r_num
                if op == "<=":
                    return t_num <= r_num
                if op == ">":
                    return t_num > r_num
                if op == "<":
                    return t_num < r_num
            except (ValueError, TypeError):
                return False

        # 2. String comparison
        t_str = str(target_val or "").strip().lower()
        r_str = rule_val_str.lower()

        if op == "=":
            return t_str == r_str
        elif op == "!=":
            return t_str != r_str
        elif op == "contains":
            return r_str in t_str if (r_str and t_str) else False
        elif op == "in":
            options = [opt.strip().lower() for opt in r_str.split(",") if opt.strip()]
            return t_str in options

        return False
