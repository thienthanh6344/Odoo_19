from odoo import fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    x_social_platform = fields.Selection(
        [
            ("facebook", "Facebook"),
            ("tiktok", "TikTok"),
            ("other", "Other"),
        ],
        string="Social Platform",
        index=True,
        tracking=True,
        help="Source social platform (Facebook, TikTok, etc.)",
    )
    x_social_profile_name = fields.Char(
        string="Social Profile Name",
        index=True,
        help="Name or handle of the customer on the social platform",
    )
    x_social_profile_url = fields.Char(
        string="Social Profile URL",
        help="Direct URL to customer's social profile",
    )
    x_social_post_url = fields.Char(
        string="Social Post URL",
        help="Direct URL to the post or ad where customer interacted",
    )
    x_social_page_url = fields.Char(
        string="Social Page/Channel URL",
        help="URL of the company Fanpage or TikTok channel",
    )
    x_social_post_text = fields.Text(
        string="Social Post Content",
        help="Content of customer's comment, message, or interaction",
    )
