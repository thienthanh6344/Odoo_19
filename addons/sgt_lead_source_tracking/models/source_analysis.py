# -*- coding: utf-8 -*-
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from odoo import models, fields, api, _


class SgtLeadSourceAnalysis(models.AbstractModel):
    _name = 'sgt.lead.source.analysis'
    _description = 'Lead Source Analytical & Recommendation Engine'

    @api.model
    def calculate_performance_score(self, conv_rate, revenue, roi, cac, won_deals):
        """
        Calculate Source Performance Score (0 - 100):
        - 30% Conversion Score: Target 25% conversion = 100 pts
        - 30% Revenue Score: Target 500M VND = 100 pts
        - 25% ROI Score: Target 500% ROI = 100 pts
        - 15% CAC Score: Target <= 2M VND = 100 pts, >= 10M VND = 0 pts
        """
        # Conversion component (0 - 100)
        c_score = min(100.0, max(0.0, (conv_rate / 25.0) * 100.0))

        # Revenue component (0 - 100)
        r_score = min(100.0, max(0.0, (revenue / 500000000.0) * 100.0))

        # ROI component (0 - 100)
        roi_score = min(100.0, max(0.0, (roi / 500.0) * 100.0)) if roi > 0 else 0.0

        # CAC component (0 - 100)
        if won_deals > 0:
            cac_score = min(100.0, max(0.0, (1.0 - (cac / 10000000.0)) * 100.0))
        else:
            cac_score = 40.0

        # Weighted composite score
        score = round((c_score * 0.30) + (r_score * 0.30) + (roi_score * 0.25) + (cac_score * 0.15), 1)
        score = max(0.0, min(100.0, score))

        # Classification
        if score >= 80.0:
            rating = 'excellent'
            rating_label = _('Excellent')
        elif score >= 60.0:
            rating = 'good'
            rating_label = _('Good')
        elif score >= 40.0:
            rating = 'average'
            rating_label = _('Average')
        else:
            rating = 'poor'
            rating_label = _('Poor')

        return score, rating, rating_label

    @api.model
    def compute_source_ranking(self, sources_list, order_by='performance_score'):
        """
        Sort sources according to specified dimension and assign ranks.
        Dimensions: performance_score, revenue, won_deals, conversion_rate, roi, cac, total_leads
        """
        reverse = True
        if order_by == 'cac':
            # For CAC, lower is better! Sort non-zero ascending, zero at the end
            sorted_sources = sorted(sources_list, key=lambda s: (s.get('cac') <= 0, s.get('cac', 0)))
        else:
            sorted_sources = sorted(sources_list, key=lambda s: s.get(order_by, 0), reverse=reverse)

        ranked = []
        for index, item in enumerate(sorted_sources, start=1):
            ranked_item = dict(item)
            ranked_item['rank'] = index
            ranked.append(ranked_item)
        return ranked

    @api.model
    def generate_recommendations(self, sources_list, campaigns_list, mom_data=None):
        """
        Rule-based strategic recommendation generator (Section 12):
        - High ROI (> 300%): Priority budget allocation recommendation
        - Low Conversion (< 10%): Lead qualification check recommendation
        - Rising CAC (> +20% MoM): CAC surge warning
        - Top Revenue: Core revenue pillar recognition
        - Negative ROI (< 0%): Budget & strategy restructuring warning
        """
        recommendations = []
        now_str = fields.Date.today().strftime('%Y-%m-%d')

        # 1. Check Sources
        for src in sources_list:
            src_name = src.get('name', 'Source')
            conv = src.get('conversion_rate', 0.0)
            roi = src.get('roi', 0.0)
            leads = src.get('total_leads', 0)
            rev = src.get('revenue', 0.0)
            score = src.get('performance_score', 0.0)

            # High ROI Recommendation
            if roi >= 300.0 and leads >= 5:
                recommendations.append({
                    'type': 'high_roi',
                    'severity': 'success',
                    'title': _('High ROI Channel: %s (%.1f%%)', src_name, roi),
                    'message': _('Source "%s" is generating exceptional returns with ROI of %.1f%%. Recommendation: Prioritize additional marketing budget to scale lead acquisition on this channel.', src_name, roi),
                    'source': src_name,
                    'campaign': False,
                    'created_at': now_str
                })

            # Low Conversion Warning
            if conv < 10.0 and leads >= 10:
                recommendations.append({
                    'type': 'low_conversion',
                    'severity': 'warning',
                    'title': _('Low Conversion Warning: %s (%.1f%%)', src_name, conv),
                    'message': _('Source "%s" has %d leads but only %.1f%% conversion rate. Recommendation: Audit lead quality, landing page targeting, or re-train sales on handling leads from this channel.', src_name, leads, conv),
                    'source': src_name,
                    'campaign': False,
                    'created_at': now_str
                })

            # Top Revenue Pillar
            if rev >= 400000000.0:
                recommendations.append({
                    'type': 'top_revenue',
                    'severity': 'info',
                    'title': _('Core Revenue Pillar: %s', src_name),
                    'message': _('Source "%s" has contributed %s VND in closed revenue. Continue maintaining key partnerships and engagement programs.', src_name, f"{int(rev):,}"),
                    'source': src_name,
                    'campaign': False,
                    'created_at': now_str
                })

        # 2. Check Campaigns
        for camp in campaigns_list:
            camp_name = camp.get('name', 'Campaign')
            roi = camp.get('roi', 0.0)
            cost = camp.get('cost', 0.0)
            usage = camp.get('budget_usage', 0.0)

            # Negative ROI Warning
            if cost > 0 and roi < 0:
                recommendations.append({
                    'type': 'negative_roi',
                    'severity': 'critical',
                    'title': _('Negative ROI Campaign: %s (%.1f%%)', camp_name, roi),
                    'message': _('Campaign "%s" currently exhibits negative ROI of %.1f%% with expenditure of %s VND. Recommendation: Pause underperforming ad sets or renegotiate vendor contracts immediately.', camp_name, roi, f"{int(cost):,}"),
                    'source': camp.get('source_name') or False,
                    'campaign': camp_name or False,
                    'created_at': now_str
                })

            # Budget Overrun Warning
            if usage >= 100.0:
                recommendations.append({
                    'type': 'budget_exceeded',
                    'severity': 'critical',
                    'title': _('Budget Exceeded: %s', camp_name),
                    'message': _('Campaign "%s" has utilized %.1f%% of its allocated budget. Further spending must be authorized by Sales Management.', camp_name, usage),
                    'source': camp.get('source_name') or False,
                    'campaign': camp_name or False,
                    'created_at': now_str
                })

        # 3. Check MoM CAC Surge
        if mom_data and mom_data.get('cac'):
            cac_change = mom_data['cac'].get('change_pct', 0.0)
            if cac_change >= 20.0:
                recommendations.append({
                    'type': 'cac_surge',
                    'severity': 'warning',
                    'title': _('CAC Surge Detected (+%.1f%% MoM)', cac_change),
                    'message': _('Customer Acquisition Cost has surged by +%.1f%% compared to last month. Recommendation: Review bidding strategies and optimize funnel drop-offs.', cac_change),
                    'source': False,
                    'campaign': False,
                    'created_at': now_str
                })

        return recommendations

    @api.model
    def compute_month_to_month_comparison(self, env, filters=None):
        """
        Compare current month vs previous month for all KPIs (Section 13).
        Safely handles previous month = 0 to avoid ZeroDivisionError.
        """
        Lead = env['crm.lead']
        Campaign = env['utm.campaign']
        today = date.today()

        # Current Month Range
        cur_start = today.replace(day=1)
        cur_end = cur_start + relativedelta(months=1, days=-1)

        # Previous Month Range
        prev_end = cur_start - relativedelta(days=1)
        prev_start = prev_end.replace(day=1)

        cur_start_str = cur_start.strftime('%Y-%m-%d 00:00:00')
        cur_end_str = cur_end.strftime('%Y-%m-%d 23:59:59')
        prev_start_str = prev_start.strftime('%Y-%m-%d 00:00:00')
        prev_end_str = prev_end.strftime('%Y-%m-%d 23:59:59')

        def _get_period_metrics(start_str, end_str):
            domain = [('create_date', '>=', start_str), ('create_date', '<=', end_str), ('active', '=', True)]
            leads = Lead.search(domain)
            lead_count = len(leads)
            won_leads = leads.filtered(lambda l: bool(l.won_status == 'won' or (l.stage_id and l.stage_id.is_won) or (l.probability and l.probability >= 100.0)))
            won_count = len(won_leads)
            rev = sum(won_leads.mapped('source_revenue'))
            conv = round((won_count / lead_count * 100.0), 2) if lead_count > 0 else 0.0

            # Cost of campaigns created or active in period
            camp_domain = [('active', '=', True), '|', ('date_start', '<=', end_str[:10]), ('date_start', '=', False)]
            camps = Campaign.search(camp_domain)
            cost = sum(camps.mapped('campaign_cost')) or 0.0

            cac = round(cost / won_count, 2) if won_count > 0 else 0.0
            roi = round(((rev - cost) / cost) * 100.0, 2) if cost > 0 else 0.0
            score, rating, _ = env['sgt.lead.source.analysis'].calculate_performance_score(conv, rev, roi, cac, won_count)

            return {
                'leads': lead_count,
                'won': won_count,
                'revenue': rev,
                'conversion_rate': conv,
                'cost': cost,
                'cac': cac,
                'roi': roi,
                'score': score,
            }

        cur_m = _get_period_metrics(cur_start_str, cur_end_str)
        prev_m = _get_period_metrics(prev_start_str, prev_end_str)

        def _calc_change(cur_val, prev_val, higher_is_better=True):
            if prev_val > 0:
                change_pct = round(((cur_val - prev_val) / prev_val) * 100.0, 1)
            else:
                change_pct = 100.0 if cur_val > 0 else 0.0

            if change_pct > 0:
                trend = 'up'
                status = 'positive' if higher_is_better else 'negative'
            elif change_pct < 0:
                trend = 'down'
                status = 'negative' if higher_is_better else 'positive'
            else:
                trend = 'flat'
                status = 'neutral'

            return {
                'current': cur_val,
                'previous': prev_val,
                'change_pct': change_pct,
                'trend': trend,
                'status': status,
            }

        return {
            'period_current': cur_start.strftime('%B %Y'),
            'period_previous': prev_start.strftime('%B %Y'),
            'leads': _calc_change(cur_m['leads'], prev_m['leads'], higher_is_better=True),
            'won': _calc_change(cur_m['won'], prev_m['won'], higher_is_better=True),
            'revenue': _calc_change(cur_m['revenue'], prev_m['revenue'], higher_is_better=True),
            'conversion_rate': _calc_change(cur_m['conversion_rate'], prev_m['conversion_rate'], higher_is_better=True),
            'cost': _calc_change(cur_m['cost'], prev_m['cost'], higher_is_better=False),
            'cac': _calc_change(cur_m['cac'], prev_m['cac'], higher_is_better=False),
            'roi': _calc_change(cur_m['roi'], prev_m['roi'], higher_is_better=True),
            'score': _calc_change(cur_m['score'], prev_m['score'], higher_is_better=True),
        }

    @api.model
    def compute_lead_funnel(self, env, base_domain=None):
        """
        Compute 4-stage funnel (Section 15):
        Stage 1: Total Leads
        Stage 2: Qualified (probability >= 20% or moved beyond Stage 1)
        Stage 3: Opportunity (probability >= 50% or in proposition stage)
        Stage 4: Won (won_status == 'won' or is_won)
        """
        Lead = env['crm.lead']
        domain = list(base_domain or [])
        domain.append(('active', '=', True))
        all_leads = Lead.search(domain)
        total = len(all_leads)

        # Stage 1: All
        s1_count = total

        # Stage 2: Qualified
        qualified = all_leads.filtered(lambda l: bool((l.probability and l.probability >= 20.0) or (l.stage_id and l.stage_id.sequence > 1) or l.won_status == 'won'))
        s2_count = len(qualified)

        # Stage 3: Opportunity
        propositions = all_leads.filtered(lambda l: bool((l.probability and l.probability >= 50.0) or (l.stage_id and l.stage_id.sequence > 2) or l.won_status == 'won'))
        s3_count = len(propositions)

        # Stage 4: Won
        won = all_leads.filtered(lambda l: bool(l.won_status == 'won' or (l.stage_id and l.stage_id.is_won) or (l.probability and l.probability >= 100.0)))
        s4_count = len(won)

        def _rate(part, whole):
            return round((part / whole * 100.0), 1) if whole > 0 else 0.0

        return [
            {'stage': _('Total Leads'), 'stage_key': 'total', 'count': s1_count, 'conversion_overall': 100.0, 'drop_rate': 0.0},
            {'stage': _('Qualified'), 'stage_key': 'qualified', 'count': s2_count, 'conversion_overall': _rate(s2_count, s1_count), 'drop_rate': round(100.0 - _rate(s2_count, s1_count), 1)},
            {'stage': _('Opportunity'), 'stage_key': 'opportunity', 'count': s3_count, 'conversion_overall': _rate(s3_count, s1_count), 'drop_rate': round(100.0 - _rate(s3_count, s2_count), 1)},
            {'stage': _('Won Deals'), 'stage_key': 'won', 'count': s4_count, 'conversion_overall': _rate(s4_count, s1_count), 'drop_rate': round(100.0 - _rate(s4_count, s3_count), 1)},
        ]

    @api.model
    def compute_drilldown_tree(self, env, base_domain=None):
        """
        Interactive Drill-Down (Section 14):
        Source -> Campaign -> Sales Team -> Salesperson -> Leads
        Clicking on a lead links directly to standard crm.lead record.
        """
        Lead = env['crm.lead']
        domain = list(base_domain or [])
        domain.append(('active', '=', True))
        leads = Lead.search(domain, order='create_date desc', limit=300)

        tree = {}
        for l in leads:
            src_name = l.lead_source_id.name if l.lead_source_id else (l.source_id.name if l.source_id else _('Unassigned Source'))
            camp_name = l.campaign_id.name if l.campaign_id else _('No Campaign')
            team_name = l.team_id.name if l.team_id else _('General Sales')
            user_name = l.user_id.name if l.user_id else _('Unassigned')

            if src_name not in tree:
                tree[src_name] = {'name': src_name, 'leads_count': 0, 'won_count': 0, 'revenue': 0.0, 'campaigns': {}}

            src_node = tree[src_name]
            src_node['leads_count'] += 1
            if l.is_won_deal:
                src_node['won_count'] += 1
                src_node['revenue'] += l.source_revenue

            if camp_name not in src_node['campaigns']:
                src_node['campaigns'][camp_name] = {'name': camp_name, 'leads_count': 0, 'won_count': 0, 'revenue': 0.0, 'teams': {}}

            camp_node = src_node['campaigns'][camp_name]
            camp_node['leads_count'] += 1
            if l.is_won_deal:
                camp_node['won_count'] += 1
                camp_node['revenue'] += l.source_revenue

            if team_name not in camp_node['teams']:
                camp_node['teams'][team_name] = {'name': team_name, 'leads_count': 0, 'won_count': 0, 'revenue': 0.0, 'users': {}}

            team_node = camp_node['teams'][team_name]
            team_node['leads_count'] += 1
            if l.is_won_deal:
                team_node['won_count'] += 1
                team_node['revenue'] += l.source_revenue

            if user_name not in team_node['users']:
                team_node['users'][user_name] = {'name': user_name, 'leads_count': 0, 'won_count': 0, 'revenue': 0.0, 'leads': []}

            user_node = team_node['users'][user_name]
            user_node['leads_count'] += 1
            if l.is_won_deal:
                user_node['won_count'] += 1
                user_node['revenue'] += l.source_revenue

            # Store max 15 lead records per leaf to keep payload lightweight
            if len(user_node['leads']) < 15:
                user_node['leads'].append({
                    'id': l.id,
                    'name': l.name or _('Unnamed Lead'),
                    'partner_name': l.contact_name or l.partner_name or (l.partner_id.name if l.partner_id else '-'),
                    'expected_revenue': l.expected_revenue or 0.0,
                    'source_revenue': l.source_revenue or 0.0,
                    'is_won': bool(l.is_won_deal),
                    'stage': l.stage_id.name if l.stage_id else '-',
                    'date': l.create_date.strftime('%Y-%m-%d') if l.create_date else '-',
                })

        # Format into nested array for easy OWL rendering
        res = []
        for s_name, s_data in tree.items():
            camp_list = []
            for c_name, c_data in s_data['campaigns'].items():
                team_list = []
                for t_name, t_data in c_data['teams'].items():
                    user_list = []
                    for u_name, u_data in t_data['users'].items():
                        user_list.append({
                            'name': u_name,
                            'leads_count': u_data['leads_count'],
                            'won_count': u_data['won_count'],
                            'revenue': u_data['revenue'],
                            'leads': u_data['leads']
                        })
                    team_list.append({
                        'name': t_name,
                        'leads_count': t_data['leads_count'],
                        'won_count': t_data['won_count'],
                        'revenue': t_data['revenue'],
                        'users': user_list
                    })
                camp_list.append({
                    'name': c_name,
                    'leads_count': c_data['leads_count'],
                    'won_count': c_data['won_count'],
                    'revenue': c_data['revenue'],
                    'teams': team_list
                })
            res.append({
                'name': s_name,
                'leads_count': s_data['leads_count'],
                'won_count': s_data['won_count'],
                'revenue': s_data['revenue'],
                'campaigns': camp_list
            })
        return res
