# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError

class ResPartner(models.Model):
    _inherit = 'res.partner'

    x_hubspot_contact_id = fields.Char(
        string='HubSpot Contact ID',
        index=True,
        copy=False,
        help='Unique identifier of the Contact from HubSpot CRM'
    )

    @api.constrains('x_hubspot_contact_id')
    def _check_unique_hubspot_contact_id(self):
        for record in self:
            if record.x_hubspot_contact_id:
                duplicate = self.search([
                    ('id', '!=', record.id),
                    ('x_hubspot_contact_id', '=', record.x_hubspot_contact_id)
                ], limit=1)
                if duplicate:
                    raise ValidationError(
                        f"HubSpot Contact ID '{record.x_hubspot_contact_id}' is already linked to Partner #{duplicate.id} ('{duplicate.name}')!"
                    )
