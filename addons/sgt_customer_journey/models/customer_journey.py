# -*- coding: utf-8 -*-
import logging
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from odoo import models, fields, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

STAGE_SELECTION = [
    ('lead', 'Lead'),
    ('contact', 'Contact'),
    ('deal', 'Deal'),
    ('sale', 'Sale'),
    ('invoice', 'Invoice'),
    ('repeat_purchase', 'Repeat Purchase'),
]

EVENT_TYPE_SELECTION = [
    ('created', 'Created'),
    ('qualified', 'Qualified'),
    ('converted', 'Converted'),
    ('won', 'Won'),
    ('lost', 'Lost'),
    ('confirmed', 'Confirmed'),
    ('invoice_created', 'Invoice Created'),
    ('invoice_paid', 'Invoice Paid'),
    ('repeat_purchase', 'Repeat Purchase'),
]


class SgtCustomerJourney(models.Model):
    _name = 'sgt.customer.journey'
    _description = 'Customer Journey Event'
    _order = 'datetime desc, id desc'
    _rec_name = 'name'

    name = fields.Char(
        string='Event Title',
        compute='_compute_name',
        store=True,
        readonly=False,
    )
    customer_id = fields.Many2one(
        comodel_name='res.partner',
        string='Customer',
        index=True,
        ondelete='cascade',
    )
    customer_name = fields.Char(
        related='customer_id.name',
        string='Customer Name',
        store=True,
        index=True,
    )
    stage = fields.Selection(
        selection=STAGE_SELECTION,
        string='Stage',
        required=True,
        index=True,
    )
    event_type = fields.Selection(
        selection=EVENT_TYPE_SELECTION,
        string='Event Type',
        required=True,
        index=True,
    )
    record_model = fields.Char(
        string='Source Model',
        index=True,
        help="Model of the source record, e.g. crm.lead, sale.order, account.move"
    )
    record_id = fields.Integer(
        string='Source Record ID',
        index=True,
    )
    record_name = fields.Char(
        string='Source Reference',
        help="Display reference of the origin document, e.g. S00021, INV/2026/0001"
    )
    datetime = fields.Datetime(
        string='Date & Time',
        required=True,
        default=fields.Datetime.now,
        index=True,
    )
    user_id = fields.Many2one(
        comodel_name='res.users',
        string='Action User',
        default=lambda self: self.env.user,
    )
    salesperson_id = fields.Many2one(
        comodel_name='res.users',
        string='Salesperson',
        index=True,
    )
    team_id = fields.Many2one(
        comodel_name='crm.team',
        string='Sales Team',
    )
    source_id = fields.Many2one(
        comodel_name='utm.source',
        string='Source',
    )
    campaign_id = fields.Many2one(
        comodel_name='utm.campaign',
        string='Campaign',
    )
    description = fields.Text(
        string='Description',
    )
    amount = fields.Monetary(
        string='Amount Total',
        currency_field='currency_id',
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Currency',
        default=lambda self: self.env.company.currency_id,
    )
    is_repeat_purchase = fields.Boolean(
        string='Is Repeat Purchase',
        default=False,
        index=True,
    )
    purchase_number = fields.Integer(
        string='Purchase #',
        default=0,
        help="1 for first sale, 2 for second repeat purchase, 3 for third, etc."
    )
    previous_event_id = fields.Many2one(
        comodel_name='sgt.customer.journey',
        string='Previous Event',
        index=True,
    )
    duration_from_previous = fields.Float(
        string='Duration (Days)',
        digits=(16, 2),
        default=0.0,
        help="Time elapsed in days from the previous event of this customer"
    )
    duration_display = fields.Char(
        string='Elapsed Time',
        compute='_compute_duration_display',
        store=True,
    )
    duplicate_key = fields.Char(
        string='Duplicate Prevention Key',
        index=True,
        help="Logical key composed of customer_id, event_type, record_model, record_id"
    )

    @api.depends('stage', 'event_type', 'record_name', 'purchase_number')
    def _compute_name(self):
        for rec in self:
            stage_dict = dict(STAGE_SELECTION)
            event_dict = dict(EVENT_TYPE_SELECTION)
            s_label = stage_dict.get(rec.stage, rec.stage or 'Journey')
            e_label = event_dict.get(rec.event_type, rec.event_type or 'Event')
            if rec.is_repeat_purchase and rec.purchase_number:
                rec.name = f"{s_label} #{rec.purchase_number}: {rec.record_name or e_label}"
            elif rec.record_name:
                rec.name = f"{s_label} - {e_label} ({rec.record_name})"
            else:
                rec.name = f"{s_label} - {e_label}"

    @api.depends('duration_from_previous')
    def _compute_duration_display(self):
        for rec in self:
            days = rec.duration_from_previous or 0.0
            if days <= 0.001:
                rec.duration_display = _("Instant")
            elif days < 1.0:
                hours = int(round(days * 24.0))
                rec.duration_display = _("%d hours", max(hours, 1))
            else:
                full_days = int(days)
                rem_hours = int(round((days - full_days) * 24.0))
                if rem_hours > 0:
                    rec.duration_display = _("%d days %d hrs", full_days, rem_hours)
                else:
                    rec.duration_display = _("%d days", full_days)

    def action_open_record(self):
        """Open the original source record (Lead, Opportunity, Sale Order, Invoice)."""
        self.ensure_one()
        if not self.record_model or not self.record_id:
            raise UserError(_("No source record reference available for this event."))
        if self.record_model not in self.env:
            raise UserError(_("Model %s does not exist.", self.record_model))
        target_rec = self.env[self.record_model].browse(self.record_id)
        if not target_rec.exists():
            raise UserError(_("The referenced %s record (ID: %s) no longer exists.", self.record_model, self.record_id))

        return {
            'type': 'ir.actions.act_window',
            'name': self.record_name or _("Source Record"),
            'res_model': self.record_model,
            'res_id': self.record_id,
            'views': [[False, 'form']],
            'target': 'current',
        }

    # =========================================================================
    # EVENT REGISTRATION & DEDUPLICATION ENGINE (Section 9 - 16)
    # =========================================================================

    @api.model
    def register_event(self, vals):
        """
        Main entry point for safely creating customer journey events with
        strict deduplication and chronological duration calculation.
        """
        customer_id = vals.get('customer_id')
        stage = vals.get('stage')
        event_type = vals.get('event_type')
        record_model = vals.get('record_model')
        record_id = vals.get('record_id')

        # Logical Key for Anti-Duplication (Section 16)
        dup_key = vals.get('duplicate_key')
        if not dup_key and customer_id and stage and event_type and record_model and record_id:
            dup_key = f"{customer_id}_{stage}_{event_type}_{record_model}_{record_id}"
            vals['duplicate_key'] = dup_key

        if dup_key:
            existing = self.search([('duplicate_key', '=', dup_key)], limit=1)
            if existing:
                _logger.debug("Customer journey event already exists for key %s (ID: %s)", dup_key, existing.id)
                return existing

        event_dt = vals.get('datetime') or fields.Datetime.now()
        if isinstance(event_dt, str):
            event_dt_obj = fields.Datetime.from_string(event_dt)
        else:
            event_dt_obj = event_dt

        # Find chronological previous event for this customer to calculate duration
        if customer_id:
            prev_event = self.search([
                ('customer_id', '=', customer_id),
                ('datetime', '<=', event_dt),
            ], order='datetime desc, id desc', limit=1)
            if prev_event:
                vals['previous_event_id'] = prev_event.id
                prev_dt = prev_event.datetime
                if prev_dt and event_dt_obj:
                    diff_seconds = (event_dt_obj - prev_dt).total_seconds()
                    vals['duration_from_previous'] = max(round(diff_seconds / 86400.0, 2), 0.0)

        record = self.create(vals)

        # Update customer partner journey aggregates
        if customer_id and self.env['res.partner'].browse(customer_id).exists():
            self.env['res.partner'].browse(customer_id)._compute_journey_metrics()

        return record

    # =========================================================================
    # ANALYTICS & DASHBOARD AGGREGATION ENGINE (Section 19 - 24)
    # =========================================================================

    @api.model
    def get_dashboard_data(self, filters=None):
        """
        Calculates KPIs, stage distribution, average step durations,
        bottleneck detection, customer funnel, and repeat purchase analysis.
        Guarantees zero division safety and handles empty database gracefully.
        """
        filters = filters or {}
        domain = [('customer_id', '!=', False)]

        # Apply Filters
        date_from = filters.get('date_from')
        date_to = filters.get('date_to')
        customer_id = filters.get('customer_id')
        salesperson_id = filters.get('salesperson_id')
        team_id = filters.get('team_id')
        stage = filters.get('stage')
        event_type = filters.get('event_type')
        source_id = filters.get('source_id')
        campaign_id = filters.get('campaign_id')

        if date_from:
            domain.append(('datetime', '>=', f"{date_from} 00:00:00"))
        if date_to:
            domain.append(('datetime', '<=', f"{date_to} 23:59:59"))
        if customer_id and customer_id != 'all':
            domain.append(('customer_id', '=', int(customer_id)))
        if salesperson_id and salesperson_id != 'all':
            domain.append(('salesperson_id', '=', int(salesperson_id)))
        if team_id and team_id != 'all':
            domain.append(('team_id', '=', int(team_id)))
        if stage and stage != 'all':
            domain.append(('stage', '=', stage))
        if event_type and event_type != 'all':
            domain.append(('event_type', '=', event_type))
        if source_id and source_id != 'all':
            domain.append(('source_id', '=', int(source_id)))
        if campaign_id and campaign_id != 'all':
            domain.append(('campaign_id', '=', int(campaign_id)))

        events = self.search(domain, order='datetime asc, id asc')

        # Distinct Customers in Scope
        distinct_customer_ids = list(set(events.mapped('customer_id.id')))
        total_customers = len(distinct_customer_ids)

        # Total Won Deals & Sales
        won_events = events.filtered(lambda e: e.event_type in ('won', 'confirmed') or e.stage in ('sale', 'invoice', 'repeat_purchase'))
        won_customer_ids = set(won_events.mapped('customer_id.id'))
        won_customers_count = len(won_customer_ids)

        # Active Journeys (last event within 30 days and not closed lost)
        now_dt = fields.Datetime.now()
        thirty_days_ago = now_dt - timedelta(days=30)
        recent_events = events.filtered(lambda e: e.datetime and e.datetime >= thirty_days_ago)
        active_customers_count = len(set(recent_events.mapped('customer_id.id')))

        # Repeat Purchases Analysis
        repeat_events = events.filtered(lambda e: e.is_repeat_purchase or e.stage == 'repeat_purchase')
        repeat_customer_ids = set(repeat_events.mapped('customer_id.id'))
        repeat_customers_count = len(repeat_customer_ids)

        repeat_rate = round((repeat_customers_count / won_customers_count * 100.0), 1) if won_customers_count > 0 else 0.0

        # Duration Calculations
        durations = [e.duration_from_previous for e in events if e.duration_from_previous > 0.0]
        avg_event_duration = round(sum(durations) / len(durations), 1) if durations else 0.0

        # Overall Customer Journey Durations (First event to Last event)
        customer_total_durations = []
        cust_events_map = {}
        for e in events:
            cust_events_map.setdefault(e.customer_id.id, []).append(e)

        for c_id, c_ev_list in cust_events_map.items():
            if len(c_ev_list) >= 2:
                t0 = c_ev_list[0].datetime
                t1 = c_ev_list[-1].datetime
                if t0 and t1:
                    customer_total_durations.append((t1 - t0).total_seconds() / 86400.0)

        avg_journey_duration = round(sum(customer_total_durations) / len(customer_total_durations), 1) if customer_total_durations else 0.0

        # =====================================================================
        # STAGE TRANSITIONS & BOTTLENECK DETECTION (Section 20 - 21)
        # =====================================================================
        transitions_def = [
            ('lead_to_contact', _('Lead → Contact'), 'lead', 'contact'),
            ('contact_to_deal', _('Contact → Deal'), 'contact', 'deal'),
            ('deal_to_sale', _('Deal → Sale'), 'deal', 'sale'),
            ('sale_to_invoice', _('Sale → Invoice'), 'sale', 'invoice'),
            ('invoice_to_repeat', _('Invoice → Repeat Purchase'), 'invoice', 'repeat_purchase'),
        ]

        step_durations = {t[0]: [] for t in transitions_def}

        for c_id, c_ev_list in cust_events_map.items():
            # Find earliest occurrence of each stage for this customer
            stage_earliest = {}
            for ev in c_ev_list:
                stg = ev.stage
                if stg not in stage_earliest or ev.datetime < stage_earliest[stg]:
                    stage_earliest[stg] = ev.datetime

            # Transitions
            if 'lead' in stage_earliest and 'contact' in stage_earliest and stage_earliest['contact'] >= stage_earliest['lead']:
                d = (stage_earliest['contact'] - stage_earliest['lead']).total_seconds() / 86400.0
                step_durations['lead_to_contact'].append(d)

            if 'contact' in stage_earliest and 'deal' in stage_earliest and stage_earliest['deal'] >= stage_earliest['contact']:
                d = (stage_earliest['deal'] - stage_earliest['contact']).total_seconds() / 86400.0
                step_durations['contact_to_deal'].append(d)

            if 'deal' in stage_earliest and 'sale' in stage_earliest and stage_earliest['sale'] >= stage_earliest['deal']:
                d = (stage_earliest['sale'] - stage_earliest['deal']).total_seconds() / 86400.0
                step_durations['deal_to_sale'].append(d)

            if 'sale' in stage_earliest and 'invoice' in stage_earliest and stage_earliest['invoice'] >= stage_earliest['sale']:
                d = (stage_earliest['invoice'] - stage_earliest['sale']).total_seconds() / 86400.0
                step_durations['sale_to_invoice'].append(d)

            if 'invoice' in stage_earliest and 'repeat_purchase' in stage_earliest and stage_earliest['repeat_purchase'] >= stage_earliest['invoice']:
                d = (stage_earliest['repeat_purchase'] - stage_earliest['invoice']).total_seconds() / 86400.0
                step_durations['invoice_to_repeat'].append(d)

        avg_durations_list = []
        bottleneck_stage = False
        bottleneck_duration = 0.0

        for key, label, from_stg, to_stg in transitions_def:
            vals_list = step_durations[key]
            avg_d = round(sum(vals_list) / len(vals_list), 1) if vals_list else 0.0
            avg_durations_list.append({
                'key': key,
                'label': label,
                'avg_days': avg_d,
                'sample_size': len(vals_list),
            })
            if avg_d > bottleneck_duration:
                bottleneck_duration = avg_d
                bottleneck_stage = label

        # =====================================================================
        # CHARTS DATA PREPARATION (Section 23)
        # =====================================================================
        # 1. Customer Funnel Progression
        funnel_stages = [
            ('lead', _('Lead'), '#3b82f6'),
            ('contact', _('Contact'), '#6366f1'),
            ('deal', _('Deal'), '#0ea5e9'),
            ('sale', _('Sale'), '#10b981'),
            ('invoice', _('Invoice'), '#059669'),
            ('repeat_purchase', _('Repeat Purchase'), '#8b5cf6'),
        ]

        funnel_counts = []
        for stg_code, stg_label, color in funnel_stages:
            c_set = set(events.filtered(lambda e: e.stage == stg_code).mapped('customer_id.id'))
            funnel_counts.append({
                'code': stg_code,
                'label': stg_label,
                'count': len(c_set),
                'color': color,
            })

        top_funnel_count = funnel_counts[0]['count'] if funnel_counts and funnel_counts[0]['count'] > 0 else (total_customers or 1)
        for fc in funnel_counts:
            fc['conversion_overall'] = round((fc['count'] / top_funnel_count * 100.0), 1) if top_funnel_count > 0 else 0.0

        # 2. Average Duration Chart
        chart2_labels = [item['label'] for item in avg_durations_list]
        chart2_values = [item['avg_days'] for item in avg_durations_list]

        # 3. Repeat Purchase Distribution (1, 2, 3, 4+)
        purchase_buckets = {'1': 0, '2': 0, '3': 0, '4+': 0}
        for c_id, c_ev_list in cust_events_map.items():
            max_p = max([ev.purchase_number for ev in c_ev_list] + [0])
            if max_p == 1:
                purchase_buckets['1'] += 1
            elif max_p == 2:
                purchase_buckets['2'] += 1
            elif max_p == 3:
                purchase_buckets['3'] += 1
            elif max_p >= 4:
                purchase_buckets['4+'] += 1

        chart4_labels = [_('1 Purchase'), _('2 Purchases'), _('3 Purchases'), _('4+ Purchases')]
        chart4_values = [purchase_buckets['1'], purchase_buckets['2'], purchase_buckets['3'], purchase_buckets['4+']]

        # 4. Journey Duration by Salesperson
        salesperson_durations = {}
        for c_id, c_ev_list in cust_events_map.items():
            sp = c_ev_list[0].salesperson_id.name or _('Unassigned')
            if len(c_ev_list) >= 2 and c_ev_list[0].datetime and c_ev_list[-1].datetime:
                d = (c_ev_list[-1].datetime - c_ev_list[0].datetime).total_seconds() / 86400.0
                salesperson_durations.setdefault(sp, []).append(d)

        chart5_labels = []
        chart5_values = []
        for sp_name, d_list in list(salesperson_durations.items())[:10]:
            chart5_labels.append(sp_name)
            chart5_values.append(round(sum(d_list) / len(d_list), 1) if d_list else 0.0)

        # Recent Timeline Feed (Top 25 events)
        timeline_events = [{
            'id': ev.id,
            'name': ev.name,
            'customer_name': ev.customer_name or _('Anonymous'),
            'customer_id': ev.customer_id.id if ev.customer_id else False,
            'stage': ev.stage,
            'stage_label': dict(STAGE_SELECTION).get(ev.stage, ev.stage),
            'event_type': ev.event_type,
            'event_label': dict(EVENT_TYPE_SELECTION).get(ev.event_type, ev.event_type),
            'record_name': ev.record_name or '-',
            'record_model': ev.record_model or '',
            'record_id': ev.record_id or 0,
            'user_name': ev.user_id.name if ev.user_id else '-',
            'datetime': ev.datetime.strftime('%Y-%m-%d %H:%M') if ev.datetime else '',
            'duration_display': ev.duration_display or _('Instant'),
            'amount': ev.amount or 0.0,
            'description': ev.description or '',
            'is_repeat_purchase': ev.is_repeat_purchase,
            'purchase_number': ev.purchase_number,
        } for ev in events[-25:]]
        timeline_events.reverse()

        # Customer Scorecard Table
        customer_table = []
        for c_id, c_ev_list in list(cust_events_map.items())[:20]:
            partner = c_ev_list[0].customer_id
            last_ev = c_ev_list[-1]
            first_ev = c_ev_list[0]
            j_duration = (last_ev.datetime - first_ev.datetime).total_seconds() / 86400.0 if (last_ev.datetime and first_ev.datetime) else 0.0
            p_count = max([ev.purchase_number for ev in c_ev_list] + [0])
            customer_table.append({
                'id': partner.id,
                'name': partner.name,
                'current_stage': last_ev.stage,
                'current_stage_label': dict(STAGE_SELECTION).get(last_ev.stage, last_ev.stage),
                'total_events': len(c_ev_list),
                'first_contact': first_ev.datetime.strftime('%Y-%m-%d') if first_ev.datetime else '-',
                'last_activity': last_ev.datetime.strftime('%Y-%m-%d') if last_ev.datetime else '-',
                'repeat_purchases': max(p_count - 1, 0) if p_count >= 1 else 0,
                'journey_days': round(j_duration, 1),
            })

        # Filter Options for UI Dropdowns
        all_customers = self.env['res.partner'].search([('id', 'in', distinct_customer_ids)], order='name asc')
        all_salespeople = self.env['res.users'].search([('share', '=', False)], order='name asc')
        all_teams = self.env['crm.team'].search([], order='name asc')
        all_sources = self.env['utm.source'].search([], order='name asc')
        all_campaigns = self.env['utm.campaign'].search([], order='name asc')

        filter_options = {
            'customers': [{'id': c.id, 'name': c.name} for c in all_customers],
            'salespeople': [{'id': u.id, 'name': u.name} for u in all_salespeople],
            'teams': [{'id': t.id, 'name': t.name} for t in all_teams],
            'sources': [{'id': s.id, 'name': s.name} for s in all_sources],
            'campaigns': [{'id': cmp.id, 'name': cmp.name} for cmp in all_campaigns],
        }

        currency = self.env.company.currency_id

        return {
            'kpi': {
                'total_customers': total_customers,
                'active_journeys': active_customers_count,
                'won_customers': won_customers_count,
                'avg_journey_duration': avg_journey_duration,
                'repeat_purchase_rate': repeat_rate,
                'repeat_customers_count': repeat_customers_count,
                'bottleneck_stage': bottleneck_stage or _('None Detected'),
                'bottleneck_duration': bottleneck_duration,
                'currency_symbol': currency.symbol or '₫',
                'currency_position': currency.position or 'after',
            },
            'funnel': funnel_counts,
            'duration_metrics': avg_durations_list,
            'charts': {
                'chart2_duration': {
                    'labels': chart2_labels,
                    'values': chart2_values,
                },
                'chart4_repeat_purchase': {
                    'labels': chart4_labels,
                    'values': chart4_values,
                },
                'chart5_salesperson_duration': {
                    'labels': chart5_labels,
                    'values': chart5_values,
                },
            },
            'timeline': timeline_events,
            'customers_table': customer_table,
            'filter_options': filter_options,
        }

    # =========================================================================
    # DEMO BENCHMARK GENERATOR (Section 31)
    # =========================================================================

    @api.model
    def action_generate_demo_data(self):
        """
        Creates 5 representative B2B customers with diverse journey storylines:
        Customer A: Full journey Lead -> Contact -> Deal -> Won -> Sale -> Invoice -> Paid -> Repeat Purchase
        Customer B: Lead -> Contact -> Deal -> Lost (competitor price)
        Customer C: Lead -> Contact -> Deal -> Won -> Sale Confirmed (In-flight)
        Customer D: Loyal Customer with 3 Repeat Purchases (Purchase #1, #2, #3)
        Customer E: Recent Inbound Lead -> Contact (Evaluating)
        """
        _logger.info("Generating demo data for sgt_customer_journey...")
        Partner = self.env['res.partner']
        Lead = self.env['crm.lead'].with_context(
            no_hubspot_sync=True,
            no_hubspot_deal_sync=True,
            tracking_disable=True,
            mail_create_nolog=True,
            mail_notrack=True
        )
        SaleOrder = self.env['sale.order'].with_context(mail_create_nolog=True, mail_notrack=True)
        AccountMove = self.env['account.move'].with_context(mail_create_nolog=True, mail_notrack=True)
        now = fields.Datetime.now()
        admin_user = self.env.user

        demo_profiles = [
            {
                'name': 'Nguyễn Văn Alpha (Công ty CP Alpha Tech)',
                'email': 'alpha@example.demo',
                'phone': '0901111222',
                'story': 'full_repeat',
            },
            {
                'name': 'Trần Thị Beta (Doanh Nghiệp Beta Logistics)',
                'email': 'beta@example.demo',
                'phone': '0902222333',
                'story': 'deal_lost',
            },
            {
                'name': 'Lê Văn Gamma (Tập Đoàn Gamma Holdings)',
                'email': 'gamma@example.demo',
                'phone': '0903333444',
                'story': 'sale_confirmed',
            },
            {
                'name': 'Phạm Thị Delta (Công ty Delta Retail Chain)',
                'email': 'delta@example.demo',
                'phone': '0904444555',
                'story': 'loyal_multi_repeat',
            },
            {
                'name': 'Hoàng Văn Epsilon (Epsilon Global Trade)',
                'email': 'epsilon@example.demo',
                'phone': '0905555666',
                'story': 'inbound_lead',
            },
        ]

        created_count = 0
        for pdata in demo_profiles:
            partner = Partner.search([('email', '=', pdata['email'])], limit=1)
            if not partner:
                partner = Partner.create({
                    'name': pdata['name'],
                    'email': pdata['email'],
                    'phone': pdata['phone'],
                    'customer_rank': 1,
                })

            story = pdata['story']
            if story == 'full_repeat':
                # Customer A: Full journey with 1 repeat purchase
                d0 = now - timedelta(days=45)
                d1 = now - timedelta(days=43)
                d2 = now - timedelta(days=40)
                d3 = now - timedelta(days=36)
                d4 = now - timedelta(days=34)
                d5 = now - timedelta(days=32)
                d6 = now - timedelta(days=28)
                d7 = now - timedelta(days=10)

                self.register_event({
                    'customer_id': partner.id, 'stage': 'lead', 'event_type': 'created',
                    'record_model': 'crm.lead', 'record_id': 9901, 'record_name': 'Alpha Lead Initial Inquiry',
                    'datetime': d0, 'user_id': admin_user.id, 'description': 'Inbound Lead from Corporate Website'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'contact', 'event_type': 'converted',
                    'record_model': 'crm.lead', 'record_id': 9901, 'record_name': partner.name,
                    'datetime': d1, 'user_id': admin_user.id, 'description': 'Lead qualified and converted to Contact'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'deal', 'event_type': 'created',
                    'record_model': 'crm.lead', 'record_id': 9901, 'record_name': 'Alpha Enterprise License Deal',
                    'datetime': d2, 'user_id': admin_user.id, 'description': 'Opportunity created for Enterprise ERP solution'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'deal', 'event_type': 'won',
                    'record_model': 'crm.lead', 'record_id': 9901, 'record_name': 'Alpha Enterprise License Deal',
                    'datetime': d3, 'user_id': admin_user.id, 'description': 'Deal closed Won - 80,000,000 VND',
                    'amount': 80000000.0
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'sale', 'event_type': 'confirmed',
                    'record_model': 'sale.order', 'record_id': 9901, 'record_name': 'SO9901',
                    'datetime': d4, 'user_id': admin_user.id, 'description': 'Sale Order SO9901 Confirmed',
                    'amount': 80000000.0, 'purchase_number': 1
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'invoice', 'event_type': 'invoice_created',
                    'record_model': 'account.move', 'record_id': 9901, 'record_name': 'INV/2026/9901',
                    'datetime': d5, 'user_id': admin_user.id, 'description': 'Invoice INV/2026/9901 Issued',
                    'amount': 80000000.0
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'invoice', 'event_type': 'invoice_paid',
                    'record_model': 'account.move', 'record_id': 9901, 'record_name': 'INV/2026/9901',
                    'datetime': d6, 'user_id': admin_user.id, 'description': 'Invoice INV/2026/9901 Fully Paid',
                    'amount': 80000000.0
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'repeat_purchase', 'event_type': 'repeat_purchase',
                    'record_model': 'sale.order', 'record_id': 9902, 'record_name': 'SO9902',
                    'datetime': d7, 'user_id': admin_user.id, 'description': 'Repeat Purchase #2: Additional 10 User Seats',
                    'amount': 120000000.0, 'is_repeat_purchase': True, 'purchase_number': 2
                })

            elif story == 'deal_lost':
                # Customer B: Lead -> Deal -> Lost
                d0 = now - timedelta(days=25)
                d1 = now - timedelta(days=22)
                d2 = now - timedelta(days=19)
                d3 = now - timedelta(days=12)

                self.register_event({
                    'customer_id': partner.id, 'stage': 'lead', 'event_type': 'created',
                    'record_model': 'crm.lead', 'record_id': 9903, 'record_name': 'Beta Logistics Lead',
                    'datetime': d0, 'user_id': admin_user.id, 'description': 'Inquiry from Facebook Ad'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'contact', 'event_type': 'converted',
                    'record_model': 'crm.lead', 'record_id': 9903, 'record_name': partner.name,
                    'datetime': d1, 'user_id': admin_user.id, 'description': 'Contact created'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'deal', 'event_type': 'created',
                    'record_model': 'crm.lead', 'record_id': 9903, 'record_name': 'Beta Fleet Automation Deal',
                    'datetime': d2, 'user_id': admin_user.id, 'description': 'Fleet tracking quotation sent'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'deal', 'event_type': 'lost',
                    'record_model': 'crm.lead', 'record_id': 9903, 'record_name': 'Beta Fleet Automation Deal',
                    'datetime': d3, 'user_id': admin_user.id, 'description': 'Deal lost: Competitor offered lower license cost'
                })

            elif story == 'sale_confirmed':
                # Customer C: Lead -> Contact -> Deal -> Won -> Sale
                d0 = now - timedelta(days=18)
                d1 = now - timedelta(days=15)
                d2 = now - timedelta(days=10)
                d3 = now - timedelta(days=5)
                d4 = now - timedelta(days=2)

                self.register_event({
                    'customer_id': partner.id, 'stage': 'lead', 'event_type': 'created',
                    'record_model': 'crm.lead', 'record_id': 9904, 'record_name': 'Gamma Holdings Deal',
                    'datetime': d0, 'user_id': admin_user.id, 'description': 'Direct Referral from Partner'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'contact', 'event_type': 'converted',
                    'record_model': 'crm.lead', 'record_id': 9904, 'record_name': partner.name,
                    'datetime': d1, 'user_id': admin_user.id, 'description': 'Contact saved in CRM'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'deal', 'event_type': 'created',
                    'record_model': 'crm.lead', 'record_id': 9904, 'record_name': 'Gamma Supply Chain Deal',
                    'datetime': d2, 'user_id': admin_user.id, 'description': 'Opportunity proposal presented'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'deal', 'event_type': 'won',
                    'record_model': 'crm.lead', 'record_id': 9904, 'record_name': 'Gamma Supply Chain Deal',
                    'datetime': d3, 'user_id': admin_user.id, 'description': 'Deal Won - 250,000,000 VND',
                    'amount': 250000000.0
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'sale', 'event_type': 'confirmed',
                    'record_model': 'sale.order', 'record_id': 9904, 'record_name': 'SO9904',
                    'datetime': d4, 'user_id': admin_user.id, 'description': 'Sale Order SO9904 Confirmed',
                    'amount': 250000000.0, 'purchase_number': 1
                })

            elif story == 'loyal_multi_repeat':
                # Customer D: Loyal customer with 3 purchases
                d0 = now - timedelta(days=80)
                d1 = now - timedelta(days=78)
                d2 = now - timedelta(days=70)
                d3 = now - timedelta(days=68)
                d4 = now - timedelta(days=65)
                d5 = now - timedelta(days=40)
                d6 = now - timedelta(days=36)
                d7 = now - timedelta(days=12)

                self.register_event({
                    'customer_id': partner.id, 'stage': 'lead', 'event_type': 'created',
                    'record_model': 'crm.lead', 'record_id': 9905, 'record_name': 'Delta Retail Inquiry',
                    'datetime': d0, 'user_id': admin_user.id, 'description': 'Exhibition booth contact'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'contact', 'event_type': 'converted',
                    'record_model': 'crm.lead', 'record_id': 9905, 'record_name': partner.name,
                    'datetime': d1, 'user_id': admin_user.id, 'description': 'Contact established'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'deal', 'event_type': 'won',
                    'record_model': 'crm.lead', 'record_id': 9905, 'record_name': 'Delta POS Setup Deal',
                    'datetime': d2, 'user_id': admin_user.id, 'description': 'Won - 50,000,000 VND',
                    'amount': 50000000.0
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'sale', 'event_type': 'confirmed',
                    'record_model': 'sale.order', 'record_id': 9905, 'record_name': 'SO9905',
                    'datetime': d3, 'user_id': admin_user.id, 'description': 'Purchase #1 Confirmed',
                    'amount': 50000000.0, 'purchase_number': 1
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'invoice', 'event_type': 'invoice_paid',
                    'record_model': 'account.move', 'record_id': 9905, 'record_name': 'INV/2026/9905',
                    'datetime': d4, 'user_id': admin_user.id, 'description': 'Invoice INV/2026/9905 Paid',
                    'amount': 50000000.0
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'repeat_purchase', 'event_type': 'repeat_purchase',
                    'record_model': 'sale.order', 'record_id': 9906, 'record_name': 'SO9906',
                    'datetime': d5, 'user_id': admin_user.id, 'description': 'Repeat Purchase #2: Branch 2 Hardware',
                    'amount': 70000000.0, 'is_repeat_purchase': True, 'purchase_number': 2
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'invoice', 'event_type': 'invoice_paid',
                    'record_model': 'account.move', 'record_id': 9906, 'record_name': 'INV/2026/9906',
                    'datetime': d6, 'user_id': admin_user.id, 'description': 'Invoice INV/2026/9906 Paid',
                    'amount': 70000000.0
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'repeat_purchase', 'event_type': 'repeat_purchase',
                    'record_model': 'sale.order', 'record_id': 9907, 'record_name': 'SO9907',
                    'datetime': d7, 'user_id': admin_user.id, 'description': 'Repeat Purchase #3: Annual Maintenance Contract',
                    'amount': 100000000.0, 'is_repeat_purchase': True, 'purchase_number': 3
                })

            elif story == 'inbound_lead':
                # Customer E: Fresh Lead -> Contact
                d0 = now - timedelta(days=3)
                d1 = now - timedelta(days=1)

                self.register_event({
                    'customer_id': partner.id, 'stage': 'lead', 'event_type': 'created',
                    'record_model': 'crm.lead', 'record_id': 9908, 'record_name': 'Epsilon Logistics Inquiry',
                    'datetime': d0, 'user_id': admin_user.id, 'description': 'Inbound contact form'
                })
                self.register_event({
                    'customer_id': partner.id, 'stage': 'contact', 'event_type': 'converted',
                    'record_model': 'crm.lead', 'record_id': 9908, 'record_name': partner.name,
                    'datetime': d1, 'user_id': admin_user.id, 'description': 'Lead verified and contact details stored'
                })

            partner._compute_journey_metrics()
            created_count += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Demo Journeys Generated'),
                'message': _('Successfully generated %d benchmark customer journeys representing Lead, Deal, Sale, Invoice, and Repeat Purchases!', created_count),
                'type': 'success',
                'sticky': False,
            }
        }
