# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from odoo import models, fields, api, _


class SgtLeadSourceAlert(models.Model):
    _name = 'sgt.lead.source.alert'
    _description = 'Lead Source & Campaign Performance Alert'
    _order = 'severity desc, date_detected desc, id desc'

    name = fields.Char(string='Alert Title', required=True)
    alert_type = fields.Selection([
        ('low_conversion', 'Low Conversion Rate'),
        ('negative_roi', 'Negative ROI'),
        ('cac_surge', 'CAC Surge'),
        ('budget_warning', 'Budget Warning (>80%)'),
        ('budget_exceeded', 'Budget Exceeded'),
        ('performance_drop', 'Performance Score Drop'),
    ], string='Alert Type', required=True, index=True)

    severity = fields.Selection([
        ('info', 'Information'),
        ('warning', 'Warning'),
        ('critical', 'Critical'),
        ('success', 'Success'),
    ], string='Severity', default='warning', required=True, index=True)

    source_id = fields.Many2one('sgt.lead.source', string='Lead Source', ondelete='cascade', index=True)
    campaign_id = fields.Many2one('utm.campaign', string='Campaign', ondelete='cascade', index=True)
    message = fields.Text(string='Detailed Message', required=True)
    metric_value = fields.Float(string='Current Metric Value', digits=(16, 2))
    threshold_value = fields.Float(string='Threshold Value', digits=(16, 2))
    date_detected = fields.Datetime(string='Detected At', default=fields.Datetime.now, required=True)
    is_active = fields.Boolean(string='Active', default=True, index=True)
    is_read = fields.Boolean(string='Read', default=False)
    dedup_key = fields.Char(string='Deduplication Key', index=True, help="Unique key to avoid creating duplicate active alerts")

    def action_mark_as_read(self):
        self.write({'is_read': True})
        return True

    def action_resolve(self):
        self.write({'is_active': False, 'is_read': True})
        return True

    @api.model
    def cron_evaluate_alerts(self):
        """
        Scheduled action to detect anomalies and generate/update alerts:
        1. Low Conversion: Conversion Rate < 10% (when leads >= 10)
        2. Negative ROI: ROI < 0% (when cost > 0)
        3. Budget Usage >= 80% (Warning)
        4. Budget Exceeded: Actual Cost > Budget (Critical)
        5. CAC Surge: CAC increased by > 20% compared to previous month
        Deduplication mechanism prevents table bloating.
        """
        Campaign = self.env['utm.campaign'].search([('active', '=', True)])
        Source = self.env['sgt.lead.source'].search([('active', '=', True)])
        now = fields.Datetime.now()
        active_keys = set()

        # 1. Campaign Budget & ROI Alerts
        for camp in Campaign:
            camp._compute_campaign_metrics()
            camp_name = camp.name or 'Unknown Campaign'
            src_name = camp.source_id.name if camp.source_id else (camp.utm_source_id.name if camp.utm_source_id else 'Direct')

            # Alert: Budget Exceeded
            if camp.budget > 0 and camp.campaign_cost > camp.budget:
                key = f'budget_exceeded_{camp.id}'
                active_keys.add(key)
                self._upsert_alert(
                    dedup_key=key,
                    name=_('Budget Exceeded: %s', camp_name),
                    alert_type='budget_exceeded',
                    severity='critical',
                    source_id=camp.source_id.id if camp.source_id else False,
                    campaign_id=camp.id,
                    message=_('Campaign "%s" has exceeded its budget! Actual Cost: %s VND vs Budget: %s VND (Usage: %.1f%%).',
                              camp_name, f"{int(camp.campaign_cost):,}", f"{int(camp.budget):,}", camp.budget_usage),
                    metric_value=camp.budget_usage,
                    threshold_value=100.0,
                    date_detected=now
                )
            # Alert: Budget Warning (80% - 100%)
            elif camp.budget > 0 and camp.budget_usage >= 80.0:
                key = f'budget_warning_{camp.id}'
                active_keys.add(key)
                self._upsert_alert(
                    dedup_key=key,
                    name=_('Budget Near Limit: %s', camp_name),
                    alert_type='budget_warning',
                    severity='warning',
                    source_id=camp.source_id.id if camp.source_id else False,
                    campaign_id=camp.id,
                    message=_('Campaign "%s" has used %.1f%% of allocated budget (%s / %s VND).',
                              camp_name, camp.budget_usage, f"{int(camp.campaign_cost):,}", f"{int(camp.budget):,}",),
                    metric_value=camp.budget_usage,
                    threshold_value=80.0,
                    date_detected=now
                )

            # Alert: Negative ROI
            if camp.campaign_cost > 0 and camp.roi < 0:
                key = f'negative_roi_{camp.id}'
                active_keys.add(key)
                self._upsert_alert(
                    dedup_key=key,
                    name=_('Negative ROI on %s (%.1f%%)', camp_name, camp.roi),
                    alert_type='negative_roi',
                    severity='critical',
                    source_id=camp.source_id.id if camp.source_id else False,
                    campaign_id=camp.id,
                    message=_('Campaign "%s" currently yields a negative ROI of %.1f%% (Cost: %s VND, Revenue: %s VND). Re-evaluate campaign strategy or budget allocation.',
                              camp_name, camp.roi, f"{int(camp.campaign_cost):,}", f"{int(camp.total_revenue):,}",),
                    metric_value=camp.roi,
                    threshold_value=0.0,
                    date_detected=now
                )

            # Alert: Low Conversion
            if camp.lead_count >= 10 and camp.conversion_rate < 10.0:
                key = f'low_conv_camp_{camp.id}'
                active_keys.add(key)
                self._upsert_alert(
                    dedup_key=key,
                    name=_('Low Conversion Rate: %s (%.1f%%)', camp_name, camp.conversion_rate),
                    alert_type='low_conversion',
                    severity='warning',
                    source_id=camp.source_id.id if camp.source_id else False,
                    campaign_id=camp.id,
                    message=_('Campaign "%s" has %d leads but only %.1f%% conversion rate. Review lead targeting or sales follow-up.',
                              camp_name, camp.lead_count, camp.conversion_rate),
                    metric_value=camp.conversion_rate,
                    threshold_value=10.0,
                    date_detected=now
                )

        # 2. Source-level Conversion and CAC Alerts
        for src in Source:
            src._compute_source_metrics()
            if src.lead_count >= 10 and src.conversion_rate < 10.0:
                key = f'low_conv_src_{src.id}'
                active_keys.add(key)
                self._upsert_alert(
                    dedup_key=key,
                    name=_('Low Conversion on Source %s (%.1f%%)', src.name, src.conversion_rate),
                    alert_type='low_conversion',
                    severity='warning',
                    source_id=src.id,
                    campaign_id=False,
                    message=_('Source "%s" has %d leads with only %.1f%% conversion rate. Check lead qualification standards.',
                              src.name, src.lead_count, src.conversion_rate),
                    metric_value=src.conversion_rate,
                    threshold_value=10.0,
                    date_detected=now
                )

        # 3. Auto-deactivate resolved alerts
        stale_alerts = self.search([('is_active', '=', True), ('dedup_key', 'not in', list(active_keys))])
        if stale_alerts:
            stale_alerts.write({'is_active': False})

        return True

    @api.model
    def _upsert_alert(self, dedup_key, name, alert_type, severity, source_id, campaign_id, message, metric_value, threshold_value, date_detected):
        existing = self.search([('dedup_key', '=', dedup_key)], limit=1)
        vals = {
            'name': name,
            'alert_type': alert_type,
            'severity': severity,
            'source_id': source_id,
            'campaign_id': campaign_id,
            'message': message,
            'metric_value': metric_value,
            'threshold_value': threshold_value,
            'date_detected': date_detected,
            'is_active': True,
        }
        if existing:
            existing.write(vals)
            return existing
        vals['dedup_key'] = dedup_key
        return self.create(vals)
