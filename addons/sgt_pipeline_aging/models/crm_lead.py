# -*- coding: utf-8 -*-
import logging
from datetime import datetime
from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    entered_stage_date = fields.Datetime(
        string='Entered Stage Date',
        default=fields.Datetime.now,
        readonly=True,
        store=True,
        index=True,
        help="Date and time when the deal entered the current stage."
    )
    age_days = fields.Integer(
        string='Stage Age (Days)',
        compute='_compute_stage_aging',
        store=True,
        index=True,
        help="Number of full days this deal has spent in the current stage."
    )
    age_days_float = fields.Float(
        string='Stage Age Precise',
        compute='_compute_stage_aging',
        store=True,
        digits=(16, 1),
    )
    days_overdue = fields.Integer(
        string='Days Overdue',
        compute='_compute_stage_aging',
        store=True,
        help="Days exceeding the maximum allowed SLA duration for the current stage."
    )
    is_overdue_stage = fields.Boolean(
        string='Stage Overdue',
        compute='_compute_stage_aging',
        store=True,
        index=True,
        help="True if the deal has stayed in the current stage longer than stage SLA."
    )
    stage_aging_status = fields.Selection(
        selection=[
            ('normal', 'On Track'),
            ('warning', 'At Risk'),
            ('overdue', 'Overdue / Stagnant'),
        ],
        string='Aging Status',
        compute='_compute_stage_aging',
        store=True,
        index=True,
        default='normal',
        help="Pipeline aging health status based on stage SLA thresholds."
    )
    aging_bracket = fields.Selection(
        selection=[
            ('b0_7', '0 - 7 Days'),
            ('b8_14', '8 - 14 Days'),
            ('b15_30', '15 - 30 Days'),
            ('b30_plus', '30+ Days'),
        ],
        string='Aging Bracket',
        compute='_compute_stage_aging',
        store=True,
        index=True,
        help="Duration tier spent in current stage."
    )
    stage_max_days = fields.Integer(
        related='stage_id.max_days',
        string='Stage Max Days',
        readonly=True,
        store=True,
    )
    stage_warning_days = fields.Integer(
        related='stage_id.warning_days',
        string='Stage Warning Days',
        readonly=True,
        store=True,
    )
    stage_history_ids = fields.One2many(
        comodel_name='sgt.pipeline.stage.history',
        inverse_name='lead_id',
        string='Stage Transition History',
    )
    overdue_alert_sent = fields.Boolean(
        string='Overdue Alert Sent',
        default=False,
        copy=False,
        help="Flag indicating escalation notification/activity has already been dispatched for this stage."
    )

    # -------------------------------------------------------------------------
    # COMPUTED AGING FIELDS
    # -------------------------------------------------------------------------

    @api.depends('entered_stage_date', 'stage_id', 'stage_id.max_days', 'stage_id.warning_days', 'probability', 'active')
    def _compute_stage_aging(self):
        now = fields.Datetime.now()
        for lead in self:
            dt_entered = lead.entered_stage_date or lead.create_date or now
            diff_seconds = (now - dt_entered).total_seconds()
            exact_days = max(diff_seconds / 86400.0, 0.0)
            int_days = int(exact_days)

            lead.age_days_float = round(exact_days, 1)
            lead.age_days = int_days

            # Aging Bracket
            if int_days <= 7:
                lead.aging_bracket = 'b0_7'
            elif int_days <= 14:
                lead.aging_bracket = 'b8_14'
            elif int_days <= 30:
                lead.aging_bracket = 'b15_30'
            else:
                lead.aging_bracket = 'b30_plus'

            # Closed / Won / Inactive Deals are considered normal
            is_won = bool(
                (lead.stage_id and lead.stage_id.is_won) or
                (lead.probability is not None and lead.probability >= 100.0) or
                getattr(lead, 'won_status', None) == 'won'
            )
            is_lost = bool(not lead.active or (lead.probability is not None and lead.probability == 0.0 and getattr(lead, 'won_status', None) == 'lost'))

            if is_won or is_lost or not lead.stage_id:
                lead.is_overdue_stage = False
                lead.days_overdue = 0
                lead.stage_aging_status = 'normal'
                continue

            max_d = lead.stage_id.max_days or 0
            warn_d = lead.stage_id.warning_days or (int(max_d * 0.7) if max_d else 0)

            if max_d > 0 and int_days >= max_d:
                lead.is_overdue_stage = True
                lead.days_overdue = int_days - max_d
                lead.stage_aging_status = 'overdue'
            elif warn_d > 0 and int_days >= warn_d:
                lead.is_overdue_stage = False
                lead.days_overdue = 0
                lead.stage_aging_status = 'warning'
            else:
                lead.is_overdue_stage = False
                lead.days_overdue = 0
                lead.stage_aging_status = 'normal'

    # -------------------------------------------------------------------------
    # ORM OVERRIDES: CREATE & WRITE
    # -------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        now = fields.Datetime.now()
        for vals in vals_list:
            if 'entered_stage_date' not in vals:
                vals['entered_stage_date'] = now

        leads = super().create(vals_list)

        History = self.env['sgt.pipeline.stage.history'].sudo()
        for lead in leads:
            try:
                if lead.stage_id:
                    History.create({
                        'lead_id': lead.id,
                        'stage_id': lead.stage_id.id,
                        'user_id': lead.user_id.id if lead.user_id else False,
                        'entered_date': lead.entered_stage_date or now,
                    })
            except Exception as e:
                _logger.error("Error creating initial stage history for lead %s: %s", lead.id, e)

        return leads

    def write(self, vals):
        now = fields.Datetime.now()
        History = self.env['sgt.pipeline.stage.history'].sudo()

        stage_changed_leads = {}
        if 'stage_id' in vals:
            new_stage_id = vals.get('stage_id')
            for lead in self:
                if lead.stage_id and lead.stage_id.id != new_stage_id:
                    stage_changed_leads[lead.id] = lead.stage_id.id

        res = super().write(vals)

        # Handle Stage Transition History
        if stage_changed_leads:
            for lead in self:
                if lead.id in stage_changed_leads:
                    try:
                        # 1. Close active stage history log
                        open_histories = History.search([
                            ('lead_id', '=', lead.id),
                            ('exit_date', '=', False),
                        ])
                        open_histories.write({'exit_date': now})

                        # 2. Update entered stage date & reset alert flag
                        lead.with_context(tracking_disable=True).write({
                            'entered_stage_date': now,
                            'overdue_alert_sent': False,
                        })

                        # 3. Create new stage history entry
                        if lead.stage_id:
                            History.create({
                                'lead_id': lead.id,
                                'stage_id': lead.stage_id.id,
                                'user_id': lead.user_id.id if lead.user_id else False,
                                'entered_date': now,
                            })
                    except Exception as e:
                        _logger.error("Error updating stage history for lead %s: %s", lead.id, e)

        return res

    # -------------------------------------------------------------------------
    # SCHEDULED ACTION & ESCALATION NOTIFICATIONS (Requirement & Advanced)
    # -------------------------------------------------------------------------

    @api.model
    def cron_check_pipeline_aging(self):
        """
        Scheduled Action (Daily):
        1. Recalculates aging for all active open opportunities.
        2. Identifies deals exceeding stage SLA threshold.
        3. Generates high-priority Manager Activity & Email Notification.
        """
        _logger.info("[Pipeline Aging] Running daily pipeline aging check & escalation cron...")
        open_leads = self.search([
            ('active', '=', True),
            ('probability', '<', 100),
            ('stage_id.is_won', '=', False),
        ])

        # Force recompute aging
        open_leads._compute_stage_aging()

        # Find overdue leads pending escalation alert
        overdue_leads = open_leads.filtered(
            lambda l: l.is_overdue_stage and not l.overdue_alert_sent and (l.stage_id.auto_activity or l.stage_id.auto_email)
        )

        _logger.info("[Pipeline Aging] Found %d overdue stagnant deals out of %d active deals.", len(overdue_leads), len(open_leads))

        notified_count = 0
        for lead in overdue_leads:
            try:
                lead._send_stage_overdue_escalation()
                lead.overdue_alert_sent = True
                notified_count += 1
            except Exception as e:
                _logger.error("Error sending pipeline escalation alert for deal %s (ID %s): %s", lead.name, lead.id, e)

        _logger.info("[Pipeline Aging] Successfully dispatched escalations for %d stagnant deals.", notified_count)
        return True

    def _get_escalation_manager(self):
        """Find the most relevant manager to notify (Stage Manager -> Team Leader -> System/User Admin)."""
        self.ensure_one()
        if self.stage_id and self.stage_id.manager_id:
            return self.stage_id.manager_id
        if self.team_id and self.team_id.user_id:
            return self.team_id.user_id
        if self.user_id and self.user_id.parent_id and self.user_id.parent_id.user_id:
            return self.user_id.parent_id.user_id
        # Fallback to Sales Manager group or Admin
        mgr_group = self.env.ref('sales_team.group_sale_manager', raise_if_not_found=False)
        if mgr_group and mgr_group.users:
            return mgr_group.users[0]
        return self.env.ref('base.user_admin', raise_if_not_found=False) or self.env.user

    def _send_stage_overdue_escalation(self):
        """
        Advanced Feature: Automatically schedule Activity and send Warning Email to Sales Manager.
        """
        self.ensure_one()
        manager = self._get_escalation_manager()
        stage = self.stage_id
        currency = self.company_currency or self.env.company.currency_id

        formatted_rev = f"{self.expected_revenue:,.0f} {currency.symbol}" if self.expected_revenue else _("Not specified")
        owner_name = self.user_id.name if self.user_id else _("Unassigned")
        days_str = str(self.age_days)
        max_str = str(stage.max_days)

        # 1. Schedule Activity for Sales Manager
        if stage.auto_activity and manager:
            activity_type = self.env.ref('mail.mail_activity_data_warning', raise_if_not_found=False) \
                or self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)

            if activity_type:
                note_html = _(
                    "<p><strong>CẢNH BÁO TIẾN ĐỘ BÁN HÀNG (Pipeline Aging):</strong></p>"
                    "<ul>"
                    "<li><strong>Deal:</strong> %s</li>"
                    "<li><strong>Giai đoạn:</strong> %s (Đã nằm <b>%s ngày</b> / Ngưỡng cho phép: <b>%s ngày</b>)</li>"
                    "<li><strong>Doanh thu kỳ vọng:</strong> %s</li>"
                    "<li><strong>Salesperson phụ trách:</strong> %s</li>"
                    "</ul>"
                    "<p>Đề nghị kiểm tra và hỗ trợ đẩy nhanh tiến độ chốt deal hoặc cập nhật lý do nghẽn tiến trình.</p>"
                ) % (self.name, stage.name, days_str, max_str, formatted_rev, owner_name)

                # Check if activity already exists
                existing_act = self.env['mail.activity'].search([
                    ('res_model', '=', 'crm.lead'),
                    ('res_id', '=', self.id),
                    ('user_id', '=', manager.id),
                    ('activity_type_id', '=', activity_type.id),
                    ('summary', 'ilike', 'Aging Warning'),
                ], limit=1)

                if not existing_act:
                    self.env['mail.activity'].create({
                        'res_model_id': self.env['ir.model']._get_id('crm.lead'),
                        'res_id': self.id,
                        'activity_type_id': activity_type.id,
                        'summary': _("Aging Warning: Deal quá hạn tại %s (%s ngày)", stage.name, days_str),
                        'note': note_html,
                        'date_deadline': fields.Date.today(),
                        'user_id': manager.id,
                    })

        # 2. Send Email via Mail Template & Post Notification
        if stage.auto_email:
            template = self.env.ref('sgt_pipeline_aging.mail_template_deal_overdue', raise_if_not_found=False)
            email_target = (manager.email_formatted or manager.email) if manager else (self.user_id.email_formatted if self.user_id else 'tranthien442005@gmail.com')
            if template:
                email_values = {
                    'email_to': email_target,
                    'email_from': self.company_id.email or 'noreply@saigontrade.vn',
                }
                template.sudo().send_mail(self.id, force_send=False, email_values=email_values)

            # Post chatter alert message with notifications
            chatter_msg = _(
                "⚠️ <strong>[CẢNH BÁO QUÁ HẠN GIAI ĐOẠN - ĐÃ GỬI EMAIL &amp; ACTIVITY]</strong><br/>"
                "Hệ thống đã gửi email cảnh báo quá hạn tới Quản lý: <b>%s</b> (&lt;%s&gt;).<br/>"
                "Cơ hội này đã lưu lại giai đoạn <b>%s</b> được <b>%s ngày</b> "
                "(vượt quá thời gian tối đa cho phép là <b>%s ngày</b>).<br/>"
                "Doanh thu kỳ vọng: <b>%s</b> | Phụ trách: <b>%s</b>"
            ) % (manager.name if manager else _("Sales Manager"), email_target, stage.name, days_str, max_str, formatted_rev, owner_name)

            partner_ids = []
            if manager and manager.partner_id:
                partner_ids.append(manager.partner_id.id)
            if self.user_id and self.user_id.partner_id:
                partner_ids.append(self.user_id.partner_id.id)

            self.message_post(
                body=chatter_msg,
                subject=_("Cảnh báo: Deal %s đã quá hạn tại giai đoạn %s", self.name, stage.name),
                partner_ids=list(set(partner_ids)),
                message_type='notification',
                subtype_xmlid='mail.mt_note',
            )

    def action_send_manual_overdue_alert(self):
        """Action button on Lead Form to manually trigger escalation alert."""
        self.ensure_one()
        self._send_stage_overdue_escalation()
        self.overdue_alert_sent = True
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Escalation Alert Sent"),
                'message': _("Overdue alert activity and notification dispatched successfully to Sales Manager!"),
                'type': 'success',
                'sticky': False,
            }
        }
