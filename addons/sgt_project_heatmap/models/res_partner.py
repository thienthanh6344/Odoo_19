# -*- coding: utf-8 -*-
from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    # Project Association (Each major project includes many contacts)
    project_ids = fields.Many2many(
        "sgt.project.heatmap",
        "sgt_project_partner_rel",
        "partner_id",
        "project_id",
        string="Associated Projects",
        help="Major projects this contact is affiliated with (e.g. Gearea, Argo, YingBo)",
    )
    contact_province = fields.Char(
        string="Province / City",
        index=True,
        help="Vietnamese Province/City for Project Heatmap analytics",
    )
    contact_district = fields.Char(
        string="District / County",
        index=True,
        help="District for Project Heatmap analytics",
    )
    contact_ward = fields.Char(
        string="Ward / Commune",
        index=True,
        help="Ward or Commune for Project Heatmap analytics",
    )
    location_source = fields.Selection(
        [
            ("goong", "Goong Geocoding"),
            ("manual", "Manual Input"),
            ("import", "Imported Data"),
        ],
        string="Location Source",
        default="manual",
        help="Identifies whether location was resolved via Goong API, manual input, or import",
    )
    geocoded_at = fields.Datetime(
        string="Geocoded At",
        help="Timestamp of last geocoding resolution",
    )
    contact_has_coordinates = fields.Boolean(
        string="Has GPS Coordinates",
        compute="_compute_contact_has_coordinates",
        store=True,
        index=True,
    )

    @api.depends("partner_latitude", "partner_longitude")
    def _compute_contact_has_coordinates(self):
        for partner in self:
            lat = partner.partner_latitude
            lng = partner.partner_longitude
            partner.contact_has_coordinates = bool(
                lat and lng and
                -90.0 <= lat <= 90.0 and
                -180.0 <= lng <= 180.0 and
                not (lat == 0.0 and lng == 0.0)
            )

    def action_reverse_geocode_goong(self):
        """
        Reverse geocodes coordinates to populate missing Ward, District, Province
        using Goong API and caches the result on the partner record.
        """
        for partner in self:
            if not partner.contact_has_coordinates:
                continue
            if partner.contact_province and partner.contact_district and partner.contact_ward:
                continue
            res = self.env["sgt.goong.service"].reverse_geocode(
                partner.partner_latitude, partner.partner_longitude
            )
            if res.get("status") == "success":
                vals = {
                    "location_source": "goong",
                    "geocoded_at": fields.Datetime.now(),
                }
                if not partner.contact_province and res.get("province"):
                    vals["contact_province"] = res["province"]
                if not partner.contact_district and res.get("district"):
                    vals["contact_district"] = res["district"]
                if not partner.contact_ward and res.get("ward"):
                    vals["contact_ward"] = res["ward"]
                partner.write(vals)
        return True
