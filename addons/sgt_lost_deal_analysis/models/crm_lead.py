# -*- coding: utf-8 -*-
import logging
from odoo import models, fields, api, exceptions, _
from .ai_keyword_analyzer import LostDealAIAnalyzer

_logger = logging.getLogger(__name__)

class CrmLead(models.Model):
    _inherit = 'crm.lead'

    competitor_id = fields.Many2one(
        comodel_name='crm.competitor',
        string='Đối thủ cạnh tranh',
        tracking=True,
        index=True,
        help="Đối thủ cạnh tranh trực tiếp giành được deal này (nếu có)."
    )
    lost_notes = fields.Text(
        string='Ghi chú nguyên nhân thất bại',
        tracking=True,
        help="Chi tiết phản hồi của khách hàng, lý do không chọn giải pháp hoặc nguyên nhân hủy dự án."
    )
    lost_date = fields.Datetime(
        string='Thời điểm thất bại',
        index=True,
        readonly=True,
        help="Ngày giờ chính xác khi cơ hội được đánh dấu là Thất bại (Lost)."
    )
    lost_category = fields.Selection([
        ('pricing', 'Giá cả & Ngân sách (Pricing & Budget)'),
        ('product_fit', 'Tính năng & Sản phẩm (Product Fit & Features)'),
        ('competitor', 'Thua Đối thủ cạnh tranh (Competitor Advantage)'),
        ('timing', 'Thời điểm & Hoãn dự án (Timing & Postponed)'),
        ('service', 'Dịch vụ & Tư vấn (Service & Responsiveness)'),
        ('authority', 'Thẩm quyền & Phê duyệt (Authority & BOD)'),
        ('other', 'Nguyên nhân khác (Other / Miscellaneous)'),
    ], string='Phân nhóm AI (Lost Category)', tracking=True, index=True, default='other',
       help="Nhóm nguyên nhân cốt lõi được AI / Keyword Engine tự động phân loại.")

    lost_keywords = fields.Char(
        string='Từ khóa phát hiện (AI Keywords)',
        help="Các từ khóa cốt lõi trích xuất tự động từ phản hồi của khách hàng."
    )
    lost_sentiment = fields.Selection([
        ('negative', 'Tiêu cực / Phàn nàn (Negative)'),
        ('neutral', 'Khách quan (Neutral)'),
        ('constructive', 'Tích cực / Hẹn dịp khác (Constructive)'),
    ], string='Sắc thái phản hồi (Sentiment)', default='neutral',
       help="Sắc thái tâm lý của khách hàng trong phản hồi thất bại.")

    ai_analysis_summary = fields.Char(
        string='AI Tóm tắt & Đánh giá',
        help="Tóm tắt phân tích tự động từ AI / NLP Engine."
    )

    is_lost_deal = fields.Boolean(
        string='Là Deal thất bại',
        compute='_compute_is_lost_deal',
        store=True,
        index=True,
        help="Cờ đánh dấu cơ hội này đã thất bại hoàn toàn (active=False và có lost_reason_id hoặc probability=0)."
    )

    @api.depends('active', 'probability', 'lost_reason_id', 'stage_id', 'stage_id.is_won')
    def _compute_is_lost_deal(self):
        for lead in self:
            is_lost = bool(
                not lead.active and (lead.lost_reason_id or (lead.probability is not None and lead.probability == 0.0))
            )
            lead.is_lost_deal = is_lost

    def _analyze_and_apply_ai_insights(self, notes=None):
        """Invoke AI NLP Engine to extract root cause, keywords, sentiment and competitor."""
        self.ensure_one()
        raw_text = notes or self.lost_notes or ''
        insights = LostDealAIAnalyzer.analyze(raw_text)

        vals = {
            'lost_category': insights.get('category', 'other'),
            'lost_keywords': insights.get('keywords', ''),
            'lost_sentiment': insights.get('sentiment', 'neutral'),
            'ai_analysis_summary': insights.get('explanation', ''),
        }

        # Auto-match competitor if not already selected
        comp_name = insights.get('competitor_name')
        if comp_name and not self.competitor_id:
            comp_rec = self.env['crm.competitor'].search([('name', 'ilike', comp_name)], limit=1)
            if not comp_rec:
                try:
                    comp_rec = self.env['crm.competitor'].create({'name': comp_name})
                except Exception:
                    comp_rec = False
            if comp_rec:
                vals['competitor_id'] = comp_rec.id

        self.write(vals)
        return insights

    # -------------------------------------------------------------------------
    # ORM OVERRIDES & MANDATORY LOST REASON ENFORCEMENT
    # -------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # If created directly as inactive lost, enforce lost reason
            if vals.get('active') is False and vals.get('probability') == 0.0:
                if not vals.get('lost_reason_id') and not self.env.context.get('bypass_lost_validation'):
                    raise exceptions.ValidationError(_(
                        "Bắt buộc phải chọn Lý do thất bại (Lost Reason) khi tạo hoặc chuyển cơ hội sang trạng thái Thất bại (Lost)!"
                    ))
                if not vals.get('lost_date'):
                    vals['lost_date'] = fields.Datetime.now()
        leads = super().create(vals_list)
        return leads

    def write(self, vals):
        now = fields.Datetime.now()
        enforce_check = False

        # Case 1: Deactivating lead (setting active=False with probability=0 or stage won=False)
        if 'active' in vals and vals['active'] is False:
            enforce_check = True

        # Case 2: Setting probability to 0 while lead is or will be inactive
        if 'probability' in vals and vals['probability'] == 0.0 and not vals.get('active', True):
            enforce_check = True

        # Case 3: Setting lost_reason_id directly
        if 'lost_reason_id' in vals and vals['lost_reason_id']:
            if 'lost_date' not in vals:
                vals['lost_date'] = now

        if enforce_check and not self.env.context.get('bypass_lost_validation'):
            for lead in self:
                # If target lead is being marked lost
                new_reason = vals.get('lost_reason_id', lead.lost_reason_id.id)
                if not new_reason:
                    raise exceptions.ValidationError(_(
                        "BẮT BUỘC CHỌN LÝ DO THẤT BẠI: Bạn phải chọn một Lý do thất bại (Lost Reason) "
                        "trước khi đóng cơ hội '%s'!"
                    ) % lead.name)
                if 'lost_date' not in vals and not lead.lost_date:
                    vals['lost_date'] = now

        res = super().write(vals)

        # Update competitor statistics if competitor was modified
        if 'competitor_id' in vals or 'expected_revenue' in vals or 'active' in vals:
            comps = (self.mapped('competitor_id') | self.env['crm.competitor'].browse([vals.get('competitor_id')] if vals.get('competitor_id') else []))
            if comps:
                try:
                    comps.recompute_stats()
                except Exception:
                    pass

        # Trigger AI analysis if lost_notes was updated or newly marked lost
        if 'lost_notes' in vals or ('active' in vals and vals['active'] is False and any(l.lost_notes for l in self)):
            for lead in self:
                if lead.lost_notes and (lead.active is False or lead.is_lost_deal):
                    try:
                        lead.with_context(bypass_lost_validation=True)._analyze_and_apply_ai_insights()
                    except Exception as e:
                        _logger.error("Error in AI analysis for lead %s: %s", lead.id, e)

        return res

    def action_reanalyze_lost_notes(self):
        """Manual action button to re-run AI keyword analysis on notes."""
        self.ensure_one()
        insights = self._analyze_and_apply_ai_insights()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("AI Phân Tích Hoàn Tất"),
                'message': insights.get('explanation', _("Đã cập nhật phân loại và từ khóa!")),
                'type': 'success',
                'sticky': False,
            }
        }
