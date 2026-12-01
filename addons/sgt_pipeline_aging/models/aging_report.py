# -*- coding: utf-8 -*-
import logging
from datetime import datetime, timedelta
from odoo import models, fields, api, tools, _

_logger = logging.getLogger(__name__)


class SgtPipelineAgingReport(models.Model):
    _name = 'sgt.pipeline.aging.report'
    _description = 'Sales Pipeline Aging Analysis'
    _auto = False
    _order = 'age_days desc, id desc'
    _rec_name = 'lead_name'

    lead_id = fields.Many2one('crm.lead', string='Deal / Opportunity', readonly=True)
    lead_name = fields.Char(string='Deal Name', readonly=True)
    partner_id = fields.Many2one('res.partner', string='Customer', readonly=True)
    user_id = fields.Many2one('res.users', string='Salesperson', readonly=True)
    team_id = fields.Many2one('crm.team', string='Sales Team', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    stage_id = fields.Many2one('crm.stage', string='Stage', readonly=True)
    entered_stage_date = fields.Datetime(string='Entered Stage Date', readonly=True)
    create_date = fields.Datetime(string='Created On', readonly=True)
    expected_revenue = fields.Monetary(string='Expected Revenue', currency_field='company_currency', readonly=True)
    company_currency = fields.Many2one('res.currency', string='Currency', readonly=True)
    probability = fields.Float(string='Probability (%)', readonly=True)
    age_days = fields.Integer(string='Age in Stage (Days)', readonly=True, aggregator='avg')
    age_days_float = fields.Float(string='Age in Stage Precise', readonly=True, aggregator='avg')
    days_overdue = fields.Integer(string='Days Overdue', readonly=True, aggregator='avg')
    is_overdue = fields.Boolean(string='Overdue SLA', readonly=True)
    stage_aging_status = fields.Selection([
        ('normal', 'On Track'),
        ('warning', 'At Risk'),
        ('overdue', 'Overdue / Stagnant'),
    ], string='Aging Status', readonly=True)
    aging_bracket = fields.Selection([
        ('b0_7', '0 - 7 Days'),
        ('b8_14', '8 - 14 Days'),
        ('b15_30', '15 - 30 Days'),
        ('b30_plus', '30+ Days'),
    ], string='Aging Bracket', readonly=True)
    max_stage_days = fields.Integer(string='Max Stage Days (SLA)', readonly=True, aggregator='avg')
    stage_sequence = fields.Integer(string='Stage Sequence', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE or REPLACE VIEW %s AS (
                SELECT
                    l.id AS id,
                    l.id AS lead_id,
                    l.name AS lead_name,
                    l.partner_id AS partner_id,
                    l.user_id AS user_id,
                    l.team_id AS team_id,
                    l.company_id AS company_id,
                    c.currency_id AS company_currency,
                    l.stage_id AS stage_id,
                    l.entered_stage_date AS entered_stage_date,
                    l.create_date AS create_date,
                    COALESCE(l.expected_revenue, 0.0) AS expected_revenue,
                    COALESCE(l.probability, 0.0) AS probability,
                    COALESCE(
                        l.age_days,
                        GREATEST(ROUND(EXTRACT(EPOCH FROM (NOW() - COALESCE(l.entered_stage_date, l.create_date, NOW()))) / 86400)::integer, 0)
                    ) AS age_days,
                    COALESCE(
                        l.age_days_float,
                        GREATEST(ROUND((EXTRACT(EPOCH FROM (NOW() - COALESCE(l.entered_stage_date, l.create_date, NOW()))) / 86400.0)::numeric, 1), 0.0)
                    ) AS age_days_float,
                    COALESCE(
                        l.days_overdue,
                        CASE
                            WHEN COALESCE(s.max_days, 0) > 0 AND (EXTRACT(EPOCH FROM (NOW() - COALESCE(l.entered_stage_date, l.create_date, NOW()))) / 86400) >= s.max_days
                            THEN GREATEST(ROUND((EXTRACT(EPOCH FROM (NOW() - COALESCE(l.entered_stage_date, l.create_date, NOW()))) / 86400) - s.max_days)::integer, 0)
                            ELSE 0
                        END
                    ) AS days_overdue,
                    COALESCE(
                        l.is_overdue_stage,
                        CASE
                            WHEN COALESCE(s.max_days, 0) > 0 AND (EXTRACT(EPOCH FROM (NOW() - COALESCE(l.entered_stage_date, l.create_date, NOW()))) / 86400) >= s.max_days THEN TRUE
                            ELSE FALSE
                        END
                    ) AS is_overdue,
                    COALESCE(
                        l.stage_aging_status,
                        CASE
                            WHEN COALESCE(s.max_days, 0) > 0 AND (EXTRACT(EPOCH FROM (NOW() - COALESCE(l.entered_stage_date, l.create_date, NOW()))) / 86400) >= s.max_days THEN 'overdue'
                            WHEN COALESCE(s.warning_days, 0) > 0 AND (EXTRACT(EPOCH FROM (NOW() - COALESCE(l.entered_stage_date, l.create_date, NOW()))) / 86400) >= s.warning_days THEN 'warning'
                            ELSE 'normal'
                        END
                    ) AS stage_aging_status,
                    COALESCE(l.aging_bracket, 'b0_7') AS aging_bracket,
                    COALESCE(s.max_days, 7) AS max_stage_days,
                    COALESCE(s.sequence, 0) AS stage_sequence
                FROM crm_lead l
                LEFT JOIN crm_stage s ON l.stage_id = s.id
                LEFT JOIN res_company c ON l.company_id = c.id
                WHERE l.active = TRUE
                  AND (l.probability IS NULL OR l.probability < 100.0)
                  AND (s.is_won IS NULL OR s.is_won = FALSE)
            )
        """ % self._table)

    def action_open_deal(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.lead_name or _("Deal Details"),
            'res_model': 'crm.lead',
            'res_id': self.lead_id.id,
            'views': [[False, 'form']],
            'target': 'current',
        }

    # =========================================================================
    # DASHBOARD AGGREGATION API
    # =========================================================================

    @api.model
    def get_dashboard_data(self, filters=None):
        """
        Calculates KPIs, Charts and Overdue Deals table for the OWL Dashboard.
        Guarantees zero-division safety and no None values.
        """
        filters = filters or {}
        domain = [
            ('active', '=', True),
            ('probability', '<', 100),
            ('stage_id.is_won', '=', False),
        ]

        if filters.get('salesperson_id'):
            domain.append(('user_id', '=', int(filters['salesperson_id'])))
        if filters.get('stage_id'):
            domain.append(('stage_id', '=', int(filters['stage_id'])))
        if filters.get('team_id'):
            domain.append(('team_id', '=', int(filters['team_id'])))

        Lead = self.env['crm.lead']
        leads = Lead.search(domain, order='age_days desc, id desc')

        total_deals = len(leads)
        total_revenue = sum(leads.mapped('expected_revenue') or [0.0])

        overdue_leads = leads.filtered(lambda l: l.is_overdue_stage)
        overdue_count = len(overdue_leads)
        overdue_revenue = sum(overdue_leads.mapped('expected_revenue') or [0.0])

        ages = [l.age_days for l in leads]
        avg_age = round(sum(ages) / len(ages), 1) if ages else 0.0

        stagnant_rate = round((overdue_count / total_deals * 100.0), 1) if total_deals > 0 else 0.0

        # Longest stagnant deal
        longest_deal = False
        if overdue_leads:
            top_lead = overdue_leads[0]
            longest_deal = {
                'id': top_lead.id,
                'name': top_lead.name,
                'stage': top_lead.stage_id.name if top_lead.stage_id else '-',
                'days': top_lead.age_days,
                'max_days': top_lead.stage_id.max_days or 0,
                'days_overdue': top_lead.days_overdue,
                'owner': top_lead.user_id.name if top_lead.user_id else _('Unassigned'),
                'revenue': top_lead.expected_revenue or 0.0,
            }

        # 1. Chart 1: Average Aging Days & Overdue Count by Stage
        stages = self.env['crm.stage'].search([], order='sequence asc')
        stage_chart_labels = []
        stage_chart_avg_age = []
        stage_chart_overdue = []

        for stg in stages:
            stg_leads = leads.filtered(lambda l: l.stage_id.id == stg.id)
            if stg_leads:
                stg_ages = [l.age_days for l in stg_leads]
                avg_d = round(sum(stg_ages) / len(stg_ages), 1) if stg_ages else 0.0
                ov_cnt = len(stg_leads.filtered(lambda l: l.is_overdue_stage))
                stage_chart_labels.append(stg.name)
                stage_chart_avg_age.append(avg_d)
                stage_chart_overdue.append(ov_cnt)

        # 2. Chart 2: Aging Bracket Distribution (0-7d, 8-14d, 15-30d, 30+d)
        bracket_counts = {'b0_7': 0, 'b8_14': 0, 'b15_30': 0, 'b30_plus': 0}
        bracket_revenue = {'b0_7': 0.0, 'b8_14': 0.0, 'b15_30': 0.0, 'b30_plus': 0.0}

        for l in leads:
            b = l.aging_bracket or 'b0_7'
            bracket_counts[b] = bracket_counts.get(b, 0) + 1
            bracket_revenue[b] = bracket_revenue.get(b, 0.0) + (l.expected_revenue or 0.0)

        bracket_chart_labels = [_('0 - 7 Days'), _('8 - 14 Days'), _('15 - 30 Days'), _('30+ Days')]
        bracket_chart_values = [
            bracket_counts['b0_7'],
            bracket_counts['b8_14'],
            bracket_counts['b15_30'],
            bracket_counts['b30_plus'],
        ]

        # 3. Chart 3: Overdue Deals by Salesperson
        salespeople_map = {}
        for l in leads:
            sp_name = l.user_id.name if l.user_id else _('Unassigned')
            if sp_name not in salespeople_map:
                salespeople_map[sp_name] = {'total': 0, 'overdue': 0, 'ages': []}
            salespeople_map[sp_name]['total'] += 1
            if l.is_overdue_stage:
                salespeople_map[sp_name]['overdue'] += 1
            salespeople_map[sp_name]['ages'].append(l.age_days)

        sp_labels = []
        sp_overdue_vals = []
        sp_avg_vals = []
        for sp_name, stats in sorted(salespeople_map.items(), key=lambda x: x[1]['overdue'], reverse=True)[:8]:
            sp_labels.append(sp_name)
            sp_overdue_vals.append(stats['overdue'])
            avg_sp = round(sum(stats['ages']) / len(stats['ages']), 1) if stats['ages'] else 0.0
            sp_avg_vals.append(avg_sp)

        # Overdue Deals Table (Top 20 most overdue)
        overdue_table = []
        for l in overdue_leads[:20]:
            currency = l.company_currency or self.env.company.currency_id
            overdue_table.append({
                'id': l.id,
                'name': l.name,
                'customer': l.partner_id.name if l.partner_id else _('No Contact'),
                'stage': l.stage_id.name if l.stage_id else '-',
                'owner': l.user_id.name if l.user_id else _('Unassigned'),
                'entered_date': l.entered_stage_date.strftime('%Y-%m-%d') if l.entered_stage_date else '-',
                'age_days': l.age_days,
                'max_days': l.stage_id.max_days or 0,
                'days_overdue': l.days_overdue,
                'expected_revenue': l.expected_revenue or 0.0,
                'currency_symbol': currency.symbol or '₫',
                'alert_sent': l.overdue_alert_sent,
            })

        # Dropdown options
        all_stages = [{'id': s.id, 'name': s.name} for s in stages]
        all_reps = [{'id': u.id, 'name': u.name} for u in self.env['res.users'].search([('share', '=', False)], order='name asc')]
        all_teams = [{'id': t.id, 'name': t.name} for t in self.env['crm.team'].search([], order='name asc')]

        currency = self.env.company.currency_id

        return {
            'kpi': {
                'total_deals': total_deals,
                'total_revenue': total_revenue,
                'overdue_count': overdue_count,
                'overdue_revenue': overdue_revenue,
                'avg_age': avg_age,
                'stagnant_rate': stagnant_rate,
                'currency_symbol': currency.symbol or '₫',
                'longest_deal': longest_deal or False,
            },
            'charts': {
                'stage_aging': {
                    'labels': stage_chart_labels,
                    'avg_age': stage_chart_avg_age,
                    'overdue': stage_chart_overdue,
                },
                'brackets': {
                    'labels': bracket_chart_labels,
                    'values': bracket_chart_values,
                },
                'salespeople': {
                    'labels': sp_labels,
                    'overdue': sp_overdue_vals,
                    'avg_age': sp_avg_vals,
                },
            },
            'overdue_table': overdue_table,
            'filter_options': {
                'stages': all_stages,
                'salespeople': all_reps,
                'teams': all_teams,
            },
        }

    # =========================================================================
    # DEMO PIPELINE BENCHMARK GENERATOR
    # =========================================================================

    @api.model
    def action_generate_demo_data(self):
        """
        Creates benchmark pipeline opportunities across all stages with
        configured SLAs and past entered_stage_dates to populate Aging Reports & Alerts.
        """
        stages = self.env['crm.stage'].search([], order='sequence asc')
        if not stages:
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': _('No Stages'), 'message': _('Please create CRM stages first.'), 'type': 'warning'}}

        admin = self.env.ref('base.user_admin')
        user_demo = self.env.ref('base.user_demo', raise_if_not_found=False) or admin

        # Ensure stages have sensible SLAs
        sla_defaults = [5, 7, 10, 14, 5]
        for idx, stg in enumerate(stages):
            days_sla = sla_defaults[idx % len(sla_defaults)]
            stg.write({
                'max_days': days_sla,
                'warning_days': max(int(days_sla * 0.7), 1),
                'manager_id': admin.id,
                'auto_activity': True,
                'auto_email': True,
            })

        now = fields.Datetime.now()
        Lead = self.env['crm.lead']
        Partner = self.env['res.partner']

        demo_deals = [
            # 1. Severely Overdue Deal (45 days in Proposition stage, SLA 10 days)
            {
                'name': 'Hệ Thống ERP Toàn Diện - Tân Á Đại Thành',
                'partner_name': 'Tân Á Đại Thành Corp',
                'stage_idx': 1 if len(stages) > 1 else 0,
                'days_ago': 45,
                'revenue': 450000000.0,
                'user': admin,
            },
            # 2. Overdue Deal (20 days in Qualified stage, SLA 7 days)
            {
                'name': 'Gói Giải Pháp CRM Đa Kênh - F88 Finance',
                'partner_name': 'F88 Finance',
                'stage_idx': 0,
                'days_ago': 20,
                'revenue': 180000000.0,
                'user': user_demo,
            },
            # 3. Warning / At Risk Deal (8 days in Negotiation stage, SLA 10 days, Warning 7 days)
            {
                'name': 'Triển Khai POS & Kho Đa Điểm - Pharmacity',
                'partner_name': 'Pharmacity Chain',
                'stage_idx': 2 if len(stages) > 2 else 0,
                'days_ago': 8,
                'revenue': 320000000.0,
                'user': admin,
            },
            # 4. On Track Fresh Deal (2 days in New stage, SLA 5 days)
            {
                'name': 'Tư Vấn Tự Động Hóa Kho Vận - LogiTech VN',
                'partner_name': 'LogiTech VietNam',
                'stage_idx': 0,
                'days_ago': 2,
                'revenue': 95000000.0,
                'user': user_demo,
            },
            # 5. Overdue Deal (32 days in Negotiation stage, SLA 10 days)
            {
                'name': 'Hợp Đồng Bảo Trì Máy Chủ - Golden Gate Group',
                'partner_name': 'Golden Gate Restaurant',
                'stage_idx': 2 if len(stages) > 2 else 0,
                'days_ago': 32,
                'revenue': 240000000.0,
                'user': admin,
            },
        ]

        created_count = 0
        for item in demo_deals:
            partner = Partner.search([('name', '=', item['partner_name'])], limit=1)
            if not partner:
                partner = Partner.create({'name': item['partner_name'], 'is_company': True})

            target_stage = stages[item['stage_idx']]
            entered_dt = now - timedelta(days=item['days_ago'])

            lead = Lead.create({
                'name': item['name'],
                'partner_id': partner.id,
                'stage_id': target_stage.id,
                'user_id': item['user'].id,
                'expected_revenue': item['revenue'],
                'probability': 50.0,
                'type': 'opportunity',
                'entered_stage_date': entered_dt,
            })

            # Backdate stage history entry
            history = self.env['sgt.pipeline.stage.history'].search([
                ('lead_id', '=', lead.id),
                ('stage_id', '=', target_stage.id),
            ], limit=1)
            if history:
                history.write({'entered_date': entered_dt})

            lead._compute_stage_aging()
            created_count += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Demo Pipeline Generated'),
                'message': _('Successfully generated %d benchmark deals with varying stage aging profiles & SLAs!', created_count),
                'type': 'success',
                'sticky': False,
            }
        }
