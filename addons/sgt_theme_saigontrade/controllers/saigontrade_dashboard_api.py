# -*- coding: utf-8 -*-
from odoo import http, fields
from odoo.http import request


class SaigonTradeDashboardController(http.Controller):

    @http.route('/saigontrade/dashboard_data', type='jsonrpc', auth='user', methods=['POST'])
    def get_dashboard_data(self):
        env = request.env
        user = env.user
        company = env.company

        # Real CRM Aggregations
        crm_lead_model = env['crm.lead'].sudo()
        total_leads = crm_lead_model.search_count([('type', '=', 'lead')])
        total_deals = crm_lead_model.search_count([('type', '=', 'opportunity')])
        won_deals = crm_lead_model.search_count([('probability', '=', 100)])

        # Read won revenue
        won_records = crm_lead_model.search_read([('probability', '=', 100)], ['expected_revenue'])
        total_revenue = sum(r.get('expected_revenue') or 0.0 for r in won_records)

        # Total contacts
        total_contacts = env['res.partner'].sudo().search_count([('active', '=', True)])

        # Conversion Rate
        conversion_rate = round((won_deals / total_deals * 100.0), 1) if total_deals > 0 else 0.0

        # Recent Deals
        recent_deal_records = crm_lead_model.search_read(
            [('type', '=', 'opportunity')],
            ['id', 'name', 'partner_id', 'expected_revenue', 'stage_id', 'x_hubspot_sync_status', 'create_date', 'user_id'],
            limit=6,
            order='create_date desc'
        )
        recent_deals = []
        for d in recent_deal_records:
            recent_deals.append({
                'id': d['id'],
                'name': d['name'] or 'Untitled Deal',
                'partner': d['partner_id'][1] if d.get('partner_id') else 'N/A',
                'revenue': d.get('expected_revenue') or 0.0,
                'stage': d['stage_id'][1] if d.get('stage_id') else 'New',
                'sync_status': d.get('x_hubspot_sync_status') or 'new',
                'salesperson': d['user_id'][1] if d.get('user_id') else 'Unassigned',
                'date': str(d.get('create_date') or '')[:10],
            })

        # Recent CV Scans
        recent_cvs = []
        if 'hrm.cv.scan' in env:
            cv_records = env['hrm.cv.scan'].sudo().search_read(
                [],
                ['id', 'name', 'job_position', 'scan_engine', 'state', 'create_date'],
                limit=5,
                order='id desc'
            )
            for c in cv_records:
                recent_cvs.append({
                    'id': c['id'],
                    'name': c['name'] or 'Candidate Document',
                    'job': c['job_position'] or 'Unassigned',
                    'engine': c['scan_engine'] or 'Gemini Vision',
                    'state': c['state'] or 'draft',
                    'date': str(c.get('create_date') or '')[:10],
                })

        return {
            'user_name': user.name,
            'company_name': company.name,
            'kpis': {
                'total_leads': total_leads,
                'total_contacts': total_contacts,
                'total_deals': total_deals,
                'won_deals': won_deals,
                'total_revenue': total_revenue,
                'conversion_rate': conversion_rate,
            },
            'recent_deals': recent_deals,
            'recent_cvs': recent_cvs,
        }

    @http.route('/saigontrade/integration_data', type='jsonrpc', auth='user', methods=['POST'])
    def get_integration_data(self):
        env = request.env

        # 1. HubSpot Status
        hubspot_token = env['ir.config_parameter'].sudo().get_param('sgt_hubspot_contact.access_token') or ''
        hubspot_contacts = env['res.partner'].sudo().search_count([('x_hubspot_contact_id', '!=', False)])
        hubspot_last_log = None
        if 'sgt.hubspot.sync.log' in env:
            last_log = env['sgt.hubspot.sync.log'].sudo().search([], limit=1, order='id desc')
            if last_log:
                hubspot_last_log = {
                    'date': str(last_log.sync_date or '')[:19],
                    'status': last_log.status or 'success',
                    'message': last_log.message or 'Last sync finished normally',
                }

        # 2. Google Sheets Queue Status
        gsheet_pending = 0
        gsheet_failed = 0
        gsheet_done = 0
        gsheet_queue_items = []
        if 'sgt.deal.gsheet.queue' in env:
            queue_model = env['sgt.deal.gsheet.queue'].sudo()
            gsheet_pending = queue_model.search_count([('state', 'in', ['draft', 'processing'])])
            gsheet_failed = queue_model.search_count([('state', '=', 'failed')])
            gsheet_done = queue_model.search_count([('state', '=', 'done')])

            recent_q = queue_model.search_read(
                [],
                ['id', 'name', 'deal_name', 'deal_x_id', 'state', 'retry_count', 'error_message', 'last_attempt', 'sync_type'],
                limit=10,
                order='id desc'
            )
            for q in recent_q:
                gsheet_queue_items.append({
                    'id': q['id'],
                    'record': q['deal_name'] or q['name'],
                    'deal_x_id': q.get('deal_x_id') or 'N/A',
                    'source': 'Odoo CRM',
                    'destination': 'Google Sheets',
                    'type': q.get('sync_type') or 'Deal Sync',
                    'status': (q['state'] or 'draft').upper(),
                    'retry_count': q.get('retry_count') or 0,
                    'error': q.get('error_message') or '',
                    'attempt': str(q.get('last_attempt') or '')[:19],
                })

        # 3. Odoo 2 Remote Status
        odoo2_active = False
        odoo2_url = 'http://127.0.0.1:8071'
        if 'sgt.remote.odoo' in env:
            remote = env['sgt.remote.odoo'].sudo().search([('active', '=', True)], limit=1)
            if remote:
                odoo2_active = True
                odoo2_url = remote.url or odoo2_url

        # 4. Social CRM Count
        crm_lead_model = env['crm.lead'].sudo()
        fb_leads = crm_lead_model.search_count([('x_social_platform', '=', 'facebook')]) if 'x_social_platform' in crm_lead_model._fields else 0
        tiktok_leads = crm_lead_model.search_count([('x_social_platform', '=', 'tiktok')]) if 'x_social_platform' in crm_lead_model._fields else 0

        return {
            'hubspot': {
                'connected': bool(hubspot_token),
                'contacts_count': hubspot_contacts,
                'last_log': hubspot_last_log,
            },
            'gsheet': {
                'connected': True,
                'pending': gsheet_pending,
                'failed': gsheet_failed,
                'done': gsheet_done,
                'queue': gsheet_queue_items,
            },
            'odoo2': {
                'connected': odoo2_active,
                'url': odoo2_url,
            },
            'social': {
                'facebook_leads': fb_leads,
                'tiktok_leads': tiktok_leads,
            }
        }
