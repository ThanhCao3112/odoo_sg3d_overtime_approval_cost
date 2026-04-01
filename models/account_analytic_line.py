# -*- coding: utf-8 -*-
from odoo import api, fields, models


class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    is_overtime = fields.Boolean(string='Là OT', default=False, index=True)
    overtime_request_id = fields.Many2one('sg3d.overtime.request', string='Yêu cầu OT', index=True, ondelete='set null')
    ot_factor = fields.Float(string='Hệ số OT', default=0.0, aggregator='avg')
    ot_base_cost = fields.Float(string='Chi phí gốc OT')
    ot_total_cost = fields.Float(string='Tổng chi phí OT')
    work_factor_label = fields.Char(
        string='Nhóm hệ số giờ',
        compute='_compute_work_factor_label',
        store=True,
        index=True,
    )

    @api.depends('is_overtime', 'ot_factor')
    def _compute_work_factor_label(self):
        for rec in self:
            if rec.is_overtime:
                factor = rec.ot_factor or 1.0
                rec.work_factor_label = f"{factor:.1f} (OT)"
            else:
                rec.work_factor_label = '1.0 (Thường)'
