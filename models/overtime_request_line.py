# -*- coding: utf-8 -*-
from odoo import models, fields, api, _

class OvertimeRequestLine(models.Model):
    _name = 'sg3d.overtime.request.line'
    _description = 'Chi tiết Phân bổ Khung giờ & Hệ số OT'
    _order = 'date_from, id'

    request_id = fields.Many2one(
        'sg3d.overtime.request',
        string='Phiếu OT',
        required=True,
        ondelete='cascade',
        index=True
    )
    rule_id = fields.Many2one('sg3d.overtime.factor.rule', string='Quy tắc áp dụng')
    name = fields.Char(string='Mô tả khung giờ', required=True)
    date_from = fields.Datetime(string='Từ thời điểm', required=True)
    date_to = fields.Datetime(string='Đến thời điểm', required=True)
    hours = fields.Float(string='Số giờ', digits=(16, 2), required=True, default=0.0)
    factor = fields.Float(string='Hệ số', digits=(16, 2), required=True, default=1.5)
    hourly_cost_at_time = fields.Float(
        string='Đơn giá / Giờ',
        related='request_id.hourly_cost_at_time',
        readonly=True
    )
    cost = fields.Float(string='Chi phí OT', compute='_compute_cost', store=True)

    @api.depends('hours', 'factor', 'request_id.hourly_cost_at_time')
    def _compute_cost(self):
        for line in self:
            hourly_cost = line.request_id.hourly_cost_at_time or 0.0
            line.cost = line.hours * line.factor * hourly_cost
