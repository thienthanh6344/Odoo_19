# -*- coding: utf-8 -*-
from odoo import models, fields, api, exceptions, _
from .ai_keyword_analyzer import LostDealAIAnalyzer

class CrmLeadLost(models.TransientModel):
    _inherit = 'crm.lead.lost'

    lost_reason_id = fields.Many2one(
        'crm.lost.reason',
        string='Lý do thất bại',
        required=True,
        help="Bắt buộc phải chọn lý do chính xác khiến cơ hội bị mất."
    )
    competitor_id = fields.Many2one(
        'crm.competitor',
        string='Đối thủ cạnh tranh',
        help="Đối thủ đã thắng deal này (nếu khách hàng chuyển sang nhà cung cấp khác)."
    )
    lost_category = fields.Selection([
        ('pricing', 'Giá cả & Ngân sách (Pricing & Budget)'),
        ('product_fit', 'Tính năng & Sản phẩm (Product Fit & Features)'),
        ('competitor', 'Thua Đối thủ cạnh tranh (Competitor Advantage)'),
        ('timing', 'Thời điểm & Hoãn dự án (Timing & Postponed)'),
        ('service', 'Dịch vụ & Tư vấn (Service & Responsiveness)'),
        ('authority', 'Thẩm quyền & Phê duyệt (Authority & BOD)'),
        ('other', 'Nguyên nhân khác (Other / Miscellaneous)'),
    ], string='Phân nhóm cốt lõi (AI Category)', default='other',
       help="AI tự động phân loại dựa trên ghi chú bạn nhập vào.")

    ai_suggestion = fields.Char(
        string='Gợi ý AI thông minh',
        readonly=True,
        help="AI phân tích ghi chú và đưa ra nhận định tự động."
    )

    @api.onchange('lost_feedback')
    def _onchange_lost_feedback(self):
        """Live AI analysis as the user types closing notes."""
        if self.lost_feedback:
            insights = LostDealAIAnalyzer.analyze(self.lost_feedback)
            self.lost_category = insights.get('category', 'other')
            self.ai_suggestion = insights.get('explanation', '')

            comp_name = insights.get('competitor_name')
            if comp_name and not self.competitor_id:
                comp_rec = self.env['crm.competitor'].search([('name', 'ilike', comp_name)], limit=1)
                if comp_rec:
                    self.competitor_id = comp_rec.id
        else:
            self.ai_suggestion = False

    def action_lost_reason_apply(self):
        self.ensure_one()
        if not self.lost_reason_id:
            raise exceptions.UserError(_("Bắt buộc phải chọn Lý do thất bại (Lost Reason) trước khi xác nhận!"))

        leads = self.lead_ids
        vals = {
            'lost_reason_id': self.lost_reason_id.id,
            'competitor_id': self.competitor_id.id if self.competitor_id else False,
            'lost_notes': self.lost_feedback or False,
            'lost_category': self.lost_category or 'other',
            'lost_date': fields.Datetime.now(),
        }

        # Apply to leads
        leads.with_context(bypass_lost_validation=True).write(vals)

        # Trigger AI analysis on leads
        for lead in leads:
            if self.lost_feedback:
                lead.with_context(bypass_lost_validation=True)._analyze_and_apply_ai_insights(self.lost_feedback)

        return super().action_lost_reason_apply()
