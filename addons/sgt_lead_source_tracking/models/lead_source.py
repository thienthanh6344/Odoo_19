# -*- coding: utf-8 -*-
from datetime import datetime, date
import json
import logging
import base64
import csv
import io
from odoo import api, fields, models, tools, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class SgtLeadSource(models.Model):
    _name = 'sgt.lead.source'
    _description = 'Lead Source'
    _order = 'name asc'

    name = fields.Char(string='Source Name', required=True, index=True)
    code = fields.Char(string='Code', index=True, help="Short code for this source, e.g. FB, TT, WEB, EVT")
    active = fields.Boolean(string='Active', default=True, help="Set to false to archive the source.")
    description = fields.Text(string='Description')
    color = fields.Integer(string='Color Index', default=0)
    utm_source_id = fields.Many2one('utm.source', string='Linked UTM Source', ondelete='set null')

    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        default=lambda self: self.env.company.currency_id
    )
    lead_count = fields.Integer(string='Total Leads', compute='_compute_source_metrics')
    won_count = fields.Integer(string='Won Deals', compute='_compute_source_metrics')
    total_revenue = fields.Monetary(
        string='Total Revenue',
        currency_field='currency_id',
        compute='_compute_source_metrics'
    )
    conversion_rate = fields.Float(
        string='Conversion Rate (%)',
        compute='_compute_source_metrics',
        help="Won Deals / Total Leads * 100"
    )

    # Financial & Advanced Metrics (Sections 10, 11)
    attributed_cost = fields.Monetary(
        string='Campaign Cost',
        currency_field='currency_id',
        compute='_compute_source_metrics'
    )
    cac = fields.Monetary(
        string='CAC',
        currency_field='currency_id',
        compute='_compute_source_metrics',
        help="Customer Acquisition Cost = Campaign Cost / Won Deals"
    )
    roi = fields.Float(
        string='ROI (%)',
        compute='_compute_source_metrics',
        help="Return On Investment = (Revenue - Cost) / Cost * 100"
    )
    performance_score = fields.Float(
        string='Performance Score',
        compute='_compute_source_metrics',
        digits=(5, 1),
        help="Weighted Score (0-100) based on Conversion (30%), Revenue (30%), ROI (25%), CAC (15%)"
    )
    performance_rating = fields.Selection([
        ('excellent', 'Excellent (80-100)'),
        ('good', 'Good (60-79)'),
        ('average', 'Average (40-59)'),
        ('poor', 'Poor (0-39)'),
    ], string='Performance Rating', compute='_compute_source_metrics')

    campaign_ids = fields.One2many('utm.campaign', 'source_id', string='Campaigns')
    alert_ids = fields.One2many('sgt.lead.source.alert', 'source_id', string='Source Alerts')

    _unique_source_name = models.Constraint(
        "UNIQUE(name)",
        "The lead source name must be unique!"
    )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        UtmSource = self.env['utm.source']
        for rec in records:
            if not rec.utm_source_id and rec.name:
                utm = UtmSource.search([('name', '=ilike', rec.name.strip())], limit=1)
                if not utm:
                    utm = UtmSource.create({'name': rec.name.strip()})
                rec.utm_source_id = utm.id
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'name' in vals:
            for rec in self:
                if rec.utm_source_id and rec.name:
                    rec.utm_source_id.write({'name': rec.name.strip()})
        return res

    def _compute_source_metrics(self):
        Lead = self.env['crm.lead']
        Campaign = self.env['utm.campaign']
        Analysis = self.env['sgt.lead.source.analysis']
        for rec in self:
            domain = [
                '|',
                ('lead_source_id', '=', rec.id),
                ('source_id', '=', rec.utm_source_id.id if rec.utm_source_id else -1)
            ]
            leads = Lead.search(domain)
            rec.lead_count = len(leads)
            won_leads = leads.filtered(lambda l: bool(l.won_status == 'won' or (l.stage_id and l.stage_id.is_won) or (l.probability and l.probability >= 100.0)))
            rec.won_count = len(won_leads)
            rec.total_revenue = sum(won_leads.mapped('source_revenue'))

            if rec.lead_count > 0:
                rec.conversion_rate = round((rec.won_count / rec.lead_count) * 100.0, 2)
            else:
                rec.conversion_rate = 0.0

            # Attributed Cost from linked campaigns
            camp_domain = ['|', ('source_id', '=', rec.id), ('utm_source_id', '=', rec.utm_source_id.id if rec.utm_source_id else -1)]
            camps = Campaign.search(camp_domain)
            rec.attributed_cost = sum(camps.mapped('campaign_cost')) or 0.0

            # CAC (ZeroDivisionError protection)
            if rec.won_count > 0:
                rec.cac = round(rec.attributed_cost / rec.won_count, 2)
            else:
                rec.cac = 0.0

            # ROI (ZeroDivisionError protection)
            if rec.attributed_cost > 0:
                rec.roi = round(((rec.total_revenue - rec.attributed_cost) / rec.attributed_cost) * 100.0, 2)
            else:
                rec.roi = 0.0

            # Performance Score & Rating
            score, rating, _ = Analysis.calculate_performance_score(
                rec.conversion_rate, rec.total_revenue, rec.roi, rec.cac, rec.won_count
            )
            rec.performance_score = score
            rec.performance_rating = rating

    def action_view_leads(self):
        self.ensure_one()
        return {
            'name': _('Leads: %s', self.name),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.lead',
            'view_mode': 'list,kanban,form,pivot,graph',
            'domain': [
                '|',
                ('lead_source_id', '=', self.id),
                ('source_id', '=', self.utm_source_id.id if self.utm_source_id else -1)
            ],
            'context': {
                'default_lead_source_id': self.id,
                'default_source_id': self.utm_source_id.id if self.utm_source_id else False,
            }
        }

    def action_view_won_deals(self):
        self.ensure_one()
        return {
            'name': _('Won Deals: %s', self.name),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.lead',
            'view_mode': 'list,kanban,form,pivot,graph',
            'domain': [
                '&',
                '|',
                ('lead_source_id', '=', self.id),
                ('source_id', '=', self.utm_source_id.id if self.utm_source_id else -1),
                '|',
                ('won_status', '=', 'won'),
                ('stage_id.is_won', '=', True)
            ],
            'context': {
                'default_lead_source_id': self.id,
                'default_source_id': self.utm_source_id.id if self.utm_source_id else False,
            }
        }

    @api.model
    def get_dashboard_data(self, filters=None):
        """
        API endpoint for OWL Executive Dashboard (Advanced Version):
        Returns:
        - kpi: Total Leads, Won Deals, Total Revenue, Conversion Rate, Total Cost, CAC, ROI, Performance Score
        - charts: 6 Visual Chart.js datasets
        - ranking: Ranked list of Sources with scores & badges
        - recommendations: Strategic rule-based recommendations
        - alerts: Automated system alerts
        - comparison: Month-to-Month KPI comparison
        - funnel: 4-stage Lead Funnel
        - goals: Campaign targets & achievements
        - budgets: Campaign budget utilization
        - drilldown: Hierarchical tree for Source -> Campaign -> Team -> Salesperson -> Leads
        - filter_options: Dropdown choices for sources, campaigns, salespeople, teams
        """
        filters = filters or {}
        date_from = filters.get('date_from')
        date_to = filters.get('date_to')
        source_id = filters.get('source_id')
        campaign_id = filters.get('campaign_id')
        user_id = filters.get('user_id')
        team_id = filters.get('team_id')
        order_by = filters.get('order_by', 'performance_score')

        domain = [('active', '=', True)]
        if date_from:
            domain.append(('create_date', '>=', f"{date_from} 00:00:00"))
        if date_to:
            domain.append(('create_date', '<=', f"{date_to} 23:59:59"))
        if source_id and source_id != 'all':
            s_rec = self.browse(int(source_id))
            utm_id = s_rec.utm_source_id.id if s_rec.utm_source_id else -1
            domain.append('|')
            domain.append(('lead_source_id', '=', int(source_id)))
            domain.append(('source_id', '=', utm_id))
        if campaign_id and campaign_id != 'all':
            domain.append(('campaign_id', '=', int(campaign_id)))
        if user_id and user_id != 'all':
            domain.append(('user_id', '=', int(user_id)))
        if team_id and team_id != 'all':
            domain.append(('team_id', '=', int(team_id)))

        Lead = self.env['crm.lead']
        Analysis = self.env['sgt.lead.source.analysis']
        all_leads = Lead.search(domain)

        total_leads = len(all_leads)
        won_leads = all_leads.filtered(lambda l: bool(l.won_status == 'won' or (l.stage_id and l.stage_id.is_won) or (l.probability and l.probability >= 100.0)))
        won_deals = len(won_leads)

        conversion_rate = round((won_deals / total_leads * 100.0), 2) if total_leads > 0 else 0.0
        total_revenue = sum(won_leads.mapped('source_revenue'))

        # Campaign Cost Calculation: Counted ONCE per Campaign (Rule #10)
        if campaign_id and campaign_id != 'all':
            camp_records = self.env['utm.campaign'].browse([int(campaign_id)])
        else:
            linked_camp_ids = all_leads.mapped('campaign_id').ids
            if linked_camp_ids:
                camp_records = self.env['utm.campaign'].browse(linked_camp_ids)
            elif not source_id or source_id == 'all':
                camp_records = self.env['utm.campaign'].search([('active', '=', True)])
            else:
                camp_records = self.env['utm.campaign'].search([('source_id', '=', int(source_id)), ('active', '=', True)])

        total_cost = sum(camp_records.mapped('campaign_cost')) or 0.0
        total_budget = sum(camp_records.mapped('budget')) or 0.0

        # CAC: Campaign Cost / Won Deals (ZeroDivision protected)
        cac = round(total_cost / won_deals, 2) if won_deals > 0 else 0.0

        # ROI: (Revenue - Campaign Cost) / Campaign Cost * 100 (ZeroDivision protected)
        roi = round(((total_revenue - total_cost) / total_cost * 100.0), 2) if total_cost > 0 else 0.0

        # Overall Composite Performance Score
        overall_score, overall_rating, overall_rating_label = Analysis.calculate_performance_score(
            conversion_rate, total_revenue, roi, cac, won_deals
        )

        palette = [
            '#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6',
            '#06b6d4', '#ec4899', '#14b8a6', '#f97316', '#6366f1'
        ]

        # Aggregate Leads by Source
        all_sources = self.search([('active', '=', True)])
        source_stats = {}
        for s in all_sources:
            s_camps = camp_records.filtered(lambda c: c.source_id.id == s.id or (c.utm_source_id and c.utm_source_id.id == s.utm_source_id.id))
            s_cost = sum(s_camps.mapped('campaign_cost')) or 0.0
            source_stats[s.name] = {
                'id': s.id,
                'name': s.name,
                'code': s.code or '',
                'total_leads': 0,
                'won_deals': 0,
                'revenue': 0.0,
                'conversion_rate': 0.0,
                'cost': s_cost,
                'cac': 0.0,
                'roi': 0.0,
                'performance_score': 0.0,
                'performance_rating': 'average',
                'performance_rating_label': _('Average'),
            }
        source_stats['Direct / Other'] = {
            'id': 0,
            'name': _('Direct / Other'),
            'code': 'OTH',
            'total_leads': 0,
            'won_deals': 0,
            'revenue': 0.0,
            'conversion_rate': 0.0,
            'cost': 0.0,
            'cac': 0.0,
            'roi': 0.0,
            'performance_score': 0.0,
            'performance_rating': 'average',
            'performance_rating_label': _('Average'),
        }

        for lead in all_leads:
            s_name = lead.lead_source_id.name or lead.source_id.name or 'Direct / Other'
            if s_name not in source_stats:
                source_stats[s_name] = {
                    'id': lead.lead_source_id.id if lead.lead_source_id else 0,
                    'name': s_name,
                    'code': 'SRC',
                    'total_leads': 0,
                    'won_deals': 0,
                    'revenue': 0.0,
                    'conversion_rate': 0.0,
                    'cost': 0.0,
                    'cac': 0.0,
                    'roi': 0.0,
                    'performance_score': 0.0,
                    'performance_rating': 'average',
                    'performance_rating_label': _('Average'),
                }
            source_stats[s_name]['total_leads'] += 1
            is_won = bool(lead.is_won_deal or lead.won_status == 'won')
            if is_won:
                source_stats[s_name]['won_deals'] += 1
                source_stats[s_name]['revenue'] += (lead.source_revenue or 0.0)

        display_sources = [
            v for v in source_stats.values()
            if v['total_leads'] > 0 or (source_id and source_id != 'all' and v['id'] == int(source_id))
        ]
        if not display_sources and source_stats:
            display_sources = list(source_stats.values())[:5]

        for s in display_sources:
            if s['total_leads'] > 0:
                s['conversion_rate'] = round((s['won_deals'] / s['total_leads'] * 100.0), 2)
            if s['won_deals'] > 0:
                s['cac'] = round(s['cost'] / s['won_deals'], 2)
            if s['cost'] > 0:
                s['roi'] = round(((s['revenue'] - s['cost']) / s['cost'] * 100.0), 2)

            score, rating, r_label = Analysis.calculate_performance_score(
                s['conversion_rate'], s['revenue'], s['roi'], s['cac'], s['won_deals']
            )
            s['performance_score'] = score
            s['performance_rating'] = rating
            s['performance_rating_label'] = r_label

        src_labels = [s['name'] for s in display_sources]
        src_leads = [s['total_leads'] for s in display_sources]
        src_wons = [s['won_deals'] for s in display_sources]
        src_revs = [s['revenue'] for s in display_sources]
        src_convs = [s['conversion_rate'] for s in display_sources]
        src_colors = [palette[i % len(palette)] for i in range(len(display_sources))]

        # Campaign Level Breakdown & Budget/Goals tracking
        all_camp_query = self.env['utm.campaign'].search([('active', '=', True)])
        camp_breakdown = []
        for camp in all_camp_query:
            c_leads = all_leads.filtered(lambda l: l.campaign_id.id == camp.id)
            c_lead_count = len(c_leads)
            c_won_leads = c_leads.filtered(lambda l: bool(l.is_won_deal or l.won_status == 'won'))
            c_won_count = len(c_won_leads)
            c_rev = sum(c_won_leads.mapped('source_revenue'))
            c_cost = camp.campaign_cost or 0.0
            c_budget = camp.budget or 0.0
            c_conv = round((c_won_count / c_lead_count * 100.0), 2) if c_lead_count > 0 else 0.0
            c_cac = round((c_cost / c_won_count), 2) if c_won_count > 0 else 0.0
            c_roi = round(((c_rev - c_cost) / c_cost * 100.0), 2) if c_cost > 0 else 0.0
            c_rem_budget = c_budget - c_cost
            c_usage = round((c_cost / c_budget * 100.0), 2) if c_budget > 0 else 0.0

            camp_breakdown.append({
                'id': camp.id,
                'name': camp.name,
                'source_name': camp.source_id.name if camp.source_id else (camp.utm_source_id.name if camp.utm_source_id else '-'),
                'event': camp.event or '-',
                'cost': c_cost,
                'budget': c_budget,
                'remaining_budget': c_rem_budget,
                'budget_usage': c_usage,
                'budget_status': camp.budget_status or ('over' if c_cost > c_budget and c_budget > 0 else 'under'),
                'leads': c_lead_count,
                'won': c_won_count,
                'revenue': c_rev,
                'conversion_rate': c_conv,
                'cac': c_cac,
                'roi': c_roi,
                # Goal targets
                'target_leads': camp.target_leads,
                'lead_achievement': round((c_lead_count / camp.target_leads * 100.0), 1) if camp.target_leads > 0 else 0.0,
                'target_won': camp.target_won,
                'won_achievement': round((c_won_count / camp.target_won * 100.0), 1) if camp.target_won > 0 else 0.0,
                'target_revenue': camp.target_revenue,
                'revenue_achievement': round((c_rev / camp.target_revenue * 100.0), 1) if camp.target_revenue > 0 else 0.0,
                'target_roi': camp.target_roi,
                'roi_achievement': round((c_roi / camp.target_roi * 100.0), 1) if camp.target_roi > 0 else 0.0,
            })

        # Chart 5: Cost vs Revenue
        c5_labels = [c['name'] for c in camp_breakdown if c['leads'] > 0 or c['cost'] > 0]
        c5_costs = [c['cost'] for c in camp_breakdown if c['leads'] > 0 or c['cost'] > 0]
        c5_revs = [c['revenue'] for c in camp_breakdown if c['leads'] > 0 or c['cost'] > 0]

        # Chart 6: ROI by Campaign
        camp_ranked_by_roi = sorted(camp_breakdown, key=lambda x: x['roi'], reverse=True)
        c6_labels = [c['name'] for c in camp_ranked_by_roi if c['cost'] > 0 or c['revenue'] > 0]
        c6_rois = [c['roi'] for c in camp_ranked_by_roi if c['cost'] > 0 or c['revenue'] > 0]
        c6_colors = ['#10b981' if r >= 0 else '#ef4444' for r in c6_rois]

        # ==========================================================
        # ADVANCED ENGINES: Ranking, MoM, Recommendations, Funnel, Drilldown
        # ==========================================================
        source_ranking = Analysis.compute_source_ranking(display_sources, order_by=order_by)
        mom_comparison = Analysis.compute_month_to_month_comparison(self.env, filters)
        recommendations = Analysis.generate_recommendations(display_sources, camp_breakdown, mom_comparison)
        funnel_data = Analysis.compute_lead_funnel(self.env, domain)
        drilldown_data = Analysis.compute_drilldown_tree(self.env, domain)

        # Active Alerts
        alert_records = self.env['sgt.lead.source.alert'].search([('is_active', '=', True)], limit=20)
        alerts_list = [{
            'id': a.id,
            'name': a.name,
            'alert_type': a.alert_type,
            'severity': a.severity,
            'message': a.message,
            'source_name': a.source_id.name if a.source_id else '-',
            'campaign_name': a.campaign_id.name if a.campaign_id else '-',
            'date': a.date_detected.strftime('%Y-%m-%d %H:%M') if a.date_detected else '-',
            'is_read': a.is_read,
        } for a in alert_records]

        # Filter option dropdowns
        filter_sources = [{'id': s.id, 'name': s.name} for s in all_sources]
        filter_campaigns = [{'id': c.id, 'name': c.name} for c in all_camp_query]
        salespeople = self.env['res.users'].search([('share', '=', False)], order='name asc')
        filter_salespeople = [{'id': u.id, 'name': u.name} for u in salespeople]
        teams = self.env['crm.team'].search([], order='name asc')
        filter_teams = [{'id': t.id, 'name': t.name} for t in teams]

        currency = self.env.company.currency_id

        return {
            'kpi': {
                'total_leads': total_leads,
                'won_deals': won_deals,
                'conversion_rate': conversion_rate,
                'total_revenue': total_revenue,
                'total_cost': total_cost,
                'total_budget': total_budget,
                'cac': cac,
                'roi': roi,
                'performance_score': overall_score,
                'performance_rating': overall_rating,
                'performance_rating_label': overall_rating_label,
                'currency_symbol': currency.symbol or '₫',
                'currency_position': currency.position or 'after',
            },
            'charts': {
                'chart1_leads_by_source': {
                    'labels': src_labels,
                    'data': src_leads,
                    'colors': src_colors
                },
                'chart2_won_by_source': {
                    'labels': src_labels,
                    'data': src_wons,
                    'colors': src_colors
                },
                'chart3_revenue_by_source': {
                    'labels': src_labels,
                    'data': src_revs,
                    'colors': src_colors
                },
                'chart4_conversion_by_source': {
                    'labels': src_labels,
                    'data': src_convs,
                    'colors': src_colors
                },
                'chart5_cost_vs_revenue': {
                    'labels': c5_labels,
                    'costs': c5_costs,
                    'revenues': c5_revs,
                },
                'chart6_roi_by_campaign': {
                    'labels': c6_labels,
                    'rois': c6_rois,
                    'colors': c6_colors
                }
            },
            'ranking': source_ranking,
            'recommendations': recommendations,
            'alerts': alerts_list,
            'comparison': mom_comparison,
            'funnel': funnel_data,
            'campaigns_table': camp_breakdown,
            'sources_table': display_sources,
            'drilldown': drilldown_data,
            'filter_options': {
                'sources': filter_sources,
                'campaigns': filter_campaigns,
                'salespeople': filter_salespeople,
                'teams': filter_teams,
            }
        }

    @api.model
    def action_export_csv_data(self, filters=None):
        """
        Export analytical performance dataset to CSV format (Section 24).
        Returns base64 encoded CSV string and filename.
        """
        data = self.get_dashboard_data(filters)
        output = io.StringIO()
        writer = csv.writer(output, delimiter=',', quotechar='"', quoting=csv.QUOTE_MINIMAL)

        # Header
        writer.writerow([
            'Channel / Source',
            'Performance Score',
            'Rating',
            'Total Leads',
            'Won Deals',
            'Conversion Rate (%)',
            'Attributed Revenue (VND)',
            'Campaign Cost (VND)',
            'CAC (VND)',
            'ROI (%)',
        ])

        for s in data.get('ranking', []):
            writer.writerow([
                s.get('name', ''),
                s.get('performance_score', 0.0),
                s.get('performance_rating_label', ''),
                s.get('total_leads', 0),
                s.get('won_deals', 0),
                f"{s.get('conversion_rate', 0.0)}%",
                int(s.get('revenue', 0.0)),
                int(s.get('cost', 0.0)),
                int(s.get('cac', 0.0)),
                f"{s.get('roi', 0.0)}%",
            ])

        writer.writerow([])
        writer.writerow(['Campaign Breakdown'])
        writer.writerow([
            'Campaign Name',
            'Source',
            'Budget (VND)',
            'Actual Cost (VND)',
            'Budget Usage (%)',
            'Leads',
            'Won',
            'Revenue (VND)',
            'CAC (VND)',
            'ROI (%)',
        ])
        for c in data.get('campaigns_table', []):
            writer.writerow([
                c.get('name', ''),
                c.get('source_name', ''),
                int(c.get('budget', 0.0)),
                int(c.get('cost', 0.0)),
                f"{c.get('budget_usage', 0.0)}%",
                c.get('leads', 0),
                c.get('won', 0),
                int(c.get('revenue', 0.0)),
                int(c.get('cac', 0.0)),
                f"{c.get('roi', 0.0)}%",
            ])

        csv_content = output.getvalue()
        output.close()
        filename = f"lead_source_performance_{fields.Date.today().strftime('%Y%m%d')}.csv"
        return {
            'filename': filename,
            'content': base64.b64encode(csv_content.encode('utf-8-sig')).decode('utf-8')
        }

    @api.model
    def action_generate_demo_data(self):
        """
        Generates realistic B2B demo data as specified in Section 27 (Advanced Version):
        1. Facebook: Leads 120, Won 20, Revenue 500M, Cost 100M, Budget 120M
        2. Website: Leads 150, Won 35, Revenue 800M, Cost 100M, Budget 100M
        3. Event: Leads 50, Won 15, Revenue 400M, Cost 50M, Budget 60M
        4. TikTok: Leads 100, Won 8, Revenue 150M, Cost 80M, Budget 70M (exceeded budget!)
        Also creates Period Campaign Goals and triggers Alert evaluation.
        """
        _logger.info("Generating demo data for sgt_lead_source_tracking (Advanced Version)...")
        Lead = self.env['crm.lead'].with_context(
            no_hubspot_deal_sync=True,
            no_hubspot_sync=True,
            tracking_disable=True,
            mail_create_nolog=True,
            mail_notrack=True
        )
        Campaign = self.env['utm.campaign']
        Stage = self.env['crm.stage']

        won_stage = Stage.search([('is_won', '=', True)], limit=1)
        new_stage = Stage.search([('is_won', '=', False)], order='sequence asc', limit=1)
        prop_stage = Stage.search([('is_won', '=', False)], order='sequence desc', limit=1)

        default_user = self.env.user

        source_defs = [
            ('Facebook', 'FB', 1, '#1877F2'),
            ('Website', 'WEB', 2, '#10B981'),
            ('Event', 'EVT', 3, '#F59E0B'),
            ('TikTok', 'TT', 4, '#000000'),
            ('HubSpot', 'HS', 5, '#FF7A59'),
            ('Referral', 'REF', 6, '#8B5CF6'),
            ('Other', 'OTH', 7, '#64748B'),
        ]
        source_map = {}
        for name, code, color, hex_code in source_defs:
            src = self.search([('name', '=ilike', name)], limit=1)
            if not src:
                src = self.create({
                    'name': name,
                    'code': code,
                    'color': color,
                    'description': f"Auto-generated {name} Lead Source"
                })
            source_map[name] = src

        # Exact Figures matching Section 27
        campaign_defs = [
            {
                'name': 'Facebook Ads October',
                'source': 'Facebook',
                'event': 'FB Ads Fall 2026',
                'cost': 100000000.0,
                'budget': 120000000.0,
                'total_leads': 120,
                'won_leads': 20,
                'total_rev': 500000000.0,
                'target_leads': 100,
                'target_won': 15,
                'target_rev': 400000000.0,
            },
            {
                'name': 'Website Lead October',
                'source': 'Website',
                'event': 'SEO & Inbound Campaign',
                'cost': 100000000.0,
                'budget': 100000000.0,
                'total_leads': 150,
                'won_leads': 35,
                'total_rev': 800000000.0,
                'target_leads': 120,
                'target_won': 30,
                'target_rev': 700000000.0,
            },
            {
                'name': 'SGT Business Event',
                'source': 'Event',
                'event': 'Vietnam Trade Expo 2026',
                'cost': 50000000.0,
                'budget': 60000000.0,
                'total_leads': 50,
                'won_leads': 15,
                'total_rev': 400000000.0,
                'target_leads': 40,
                'target_won': 10,
                'target_rev': 300000000.0,
            },
            {
                'name': 'TikTok Viral October',
                'source': 'TikTok',
                'event': 'TikTok Brand Challenge',
                'cost': 80000000.0,
                'budget': 70000000.0,  # Exceeded budget -> Triggers Alert!
                'total_leads': 100,
                'won_leads': 8,         # 8% conv -> Triggers Low Conversion Alert!
                'total_rev': 150000000.0,
                'target_leads': 120,
                'target_won': 15,
                'target_rev': 250000000.0,
            },
        ]

        created_lead_count = 0
        Goal = self.env['sgt.campaign.goal']
        for cdef in campaign_defs:
            camp = Campaign.search([('name', '=', cdef['name'])], limit=1)
            src = source_map[cdef['source']]
            camp_vals = {
                'name': cdef['name'],
                'source_id': src.id,
                'utm_source_id': src.utm_source_id.id if src.utm_source_id else False,
                'event': cdef['event'],
                'campaign_cost': cdef['cost'],
                'budget': cdef['budget'],
                'target_leads': cdef['target_leads'],
                'target_won': cdef['target_won'],
                'target_revenue': cdef['target_rev'],
                'target_roi': 300.0,
                'date_start': '2026-10-01',
                'date_end': '2026-10-31',
                'description': f"Advanced Demo Campaign for {cdef['name']}"
            }
            if not camp:
                camp = Campaign.create(camp_vals)
            else:
                camp.write(camp_vals)

            # Ensure Campaign Goal record exists
            existing_goal = Goal.search([('campaign_id', '=', camp.id)], limit=1)
            if not existing_goal:
                Goal.create({
                    'name': f"Q4 2026 Goal - {cdef['name']}",
                    'campaign_id': camp.id,
                    'period_type': 'monthly',
                    'date_start': '2026-10-01',
                    'date_end': '2026-10-31',
                    'target_leads': cdef['target_leads'],
                    'target_won': cdef['target_won'],
                    'target_revenue': cdef['target_rev'],
                    'target_roi': 300.0,
                })

            existing_count = Lead.search_count([('campaign_id', '=', camp.id)])
            if existing_count >= cdef['total_leads']:
                continue

            to_create = cdef['total_leads'] - existing_count
            won_needed = cdef['won_leads']
            rev_per_won = cdef['total_rev'] / cdef['won_leads'] if cdef['won_leads'] > 0 else 0.0

            leads_vals = []
            for i in range(to_create):
                is_won = (i < won_needed)
                is_qualified = (i < (won_needed * 2))
                lead_vals = {
                    'name': f"Demo Lead {cdef['source']} #{existing_count + i + 1} - {cdef['name']}",
                    'lead_source_id': src.id,
                    'source_id': src.utm_source_id.id if src.utm_source_id else False,
                    'campaign_id': camp.id,
                    'sgt_event': cdef['event'] if hasattr(Lead, 'sgt_event') else False,
                    'user_id': default_user.id,
                    'probability': 100.0 if is_won else (60.0 if is_qualified else 10.0),
                    'stage_id': won_stage.id if is_won and won_stage else (prop_stage.id if is_qualified and prop_stage else (new_stage.id if new_stage else False)),
                    'expected_revenue': rev_per_won if is_won else 15000000.0,
                    'type': 'opportunity' if is_won or is_qualified else 'lead',
                }
                leads_vals.append(lead_vals)

            if leads_vals:
                Lead.create(leads_vals)
                created_lead_count += len(leads_vals)

        # Trigger automatic alert generation based on demo data
        self.env['sgt.lead.source.alert'].cron_evaluate_alerts()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Advanced Demo Data Loaded'),
                'message': _('Generated %d demo leads across Facebook (120), Website (150), Event (50), and TikTok (100) with campaign goals, budgets, and automated alerts!', created_lead_count),
                'sticky': False,
                'type': 'success',
            }
        }


class UtmSourceInherit(models.Model):
    _inherit = 'utm.source'

    code = fields.Char(string='Source Code', help="Short code for this source, e.g. FB, TT, WEB, EVT")
    active = fields.Boolean(string='Active', default=True)
    description = fields.Text(string='Description')
    color = fields.Integer(string='Color Index', default=0)
    lead_source_id = fields.Many2one('sgt.lead.source', string='Lead Source Profile', ondelete='set null')

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        SgtSource = self.env['sgt.lead.source']
        for rec in records:
            if not rec.lead_source_id and rec.name:
                sgt_s = SgtSource.search([('name', '=ilike', rec.name.strip())], limit=1)
                if not sgt_s:
                    sgt_s = SgtSource.create({
                        'name': rec.name.strip(),
                        'utm_source_id': rec.id,
                    })
                rec.lead_source_id = sgt_s.id
                if not sgt_s.utm_source_id:
                    sgt_s.utm_source_id = rec.id
        return records
