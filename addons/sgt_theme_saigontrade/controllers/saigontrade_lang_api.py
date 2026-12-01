# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request


class SaigonTradeLanguageController(http.Controller):

    @http.route('/saigontrade/get_active_langs', type='jsonrpc', auth='user', methods=['POST'])
    def get_active_langs(self):
        langs = request.env['res.lang'].sudo().search_read(
            [('active', '=', True)],
            ['id', 'name', 'code', 'iso_code']
        )
        flag_map = {
            'vi_VN': '🇻🇳',
            'en_US': '🇬🇧',
            'fr_FR': '🇫🇷',
            'de_DE': '🇩🇪',
            'ja_JP': '🇯🇵',
            'zh_CN': '🇨🇳',
        }
        res_langs = []
        for l in langs:
            name_clean = l['name'].split(' / ')[-1] if ' / ' in l['name'] else l['name']
            res_langs.append({
                'id': l['id'],
                'code': l['code'],
                'name': name_clean,
                'full_name': l['name'],
                'flag': flag_map.get(l['code'], '🌐')
            })
        current_lang = request.env.user.lang or request.env.context.get('lang') or 'vi_VN'
        return {
            'current_lang': current_lang,
            'languages': res_langs,
        }

    @http.route('/saigontrade/set_lang', type='jsonrpc', auth='user', methods=['POST'])
    def set_user_lang(self, lang):
        active_langs = request.env['res.lang'].sudo().search([
            ('code', '=', lang),
            ('active', '=', True)
        ])
        if not active_langs:
            return {'success': False, 'error': f'Language {lang} is not active.'}

        # Update user preference
        user = request.env.user
        user.sudo().write({'lang': lang})
        if user.partner_id:
            user.partner_id.sudo().write({'lang': lang})

        if hasattr(request, 'future_response'):
            request.future_response.set_cookie('frontend_lang', lang, max_age=365 * 24 * 3600)
        return {'success': True, 'lang': lang}

    @http.route('/saigontrade/switch_frontend_lang/<string:lang_code>', type='http', auth='public')
    def switch_frontend_lang(self, lang_code, redirect=None):
        if lang_code not in ['vi_VN', 'en_US']:
            lang_code = 'vi_VN'
        redirect_url = redirect or '/web/login'
        if request.env.user and request.env.user._is_internal():
            try:
                request.env.user.sudo().write({'lang': lang_code})
                if request.env.user.partner_id:
                    request.env.user.partner_id.sudo().write({'lang': lang_code})
            except Exception:
                pass
        response = request.redirect(redirect_url)
        response.set_cookie('frontend_lang', lang_code, max_age=365 * 24 * 3600)
        return response
