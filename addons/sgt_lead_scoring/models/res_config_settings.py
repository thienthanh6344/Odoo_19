# -*- coding: utf-8 -*-
from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sgt_cold_max_score = fields.Integer(
        string="Cold Max Score",
        default=39,
        config_parameter="sgt_lead_scoring.cold_max_score",
        help="Maximum score to be classified as COLD (default: 39). Leads with score <= this value are COLD.",
    )
    sgt_warm_max_score = fields.Integer(
        string="Warm Max Score",
        default=69,
        config_parameter="sgt_lead_scoring.warm_max_score",
        help="Maximum score to be classified as WARM (default: 69). Leads with score between (cold_max+1) and warm_max are WARM.",
    )
    sgt_hot_min_score = fields.Integer(
        string="Hot Min Score",
        default=70,
        config_parameter="sgt_lead_scoring.hot_min_score",
        help="Minimum score to be classified as HOT (default: 70). Leads with score >= this value are HOT.",
    )
