# -*- coding: utf-8 -*-
from odoo import models, fields, api, _

class OvertimeFactorRule(models.Model):
    _name = 'sg3d.overtime.factor.rule'
    _description = 'Quy tắc Hệ số Tăng ca'
    _order = 'sequence, id'

    name = fields.Char(string='Tên quy tắc', required=True)
    sequence = fields.Integer(string='Thứ tự ưu tiên', default=10)
    day_type = fields.Selection([
        ('weekday', 'Ngày thường (Thứ 2 - Thứ 6)'),
        ('saturday', 'Thứ 7'),
        ('sunday', 'Chủ Nhật'),
        ('holiday', 'Ngày Lễ / Tết'),
    ], string='Áp dụng cho ngày', required=True, default='weekday')
    hour_from = fields.Float(
        string='Từ giờ (24h)',
        default=0.0,
        required=True,
        help='Giờ bắt đầu áp dụng theo giờ địa phương (VD: 8.0 = 08:00, 12.0 = 12:00, 17.5 = 17:30)'
    )
    hour_to = fields.Float(
        string='Đến giờ (24h)',
        default=24.0,
        required=True,
        help='Giờ kết thúc áp dụng theo giờ địa phương (VD: 12.0 = 12:00, 24.0 = 24:00)'
    )
    rule_type = fields.Selection([
        ('ot', 'Tính làm thêm giờ (OT)'),
        ('work_hour', 'Giờ làm việc tiêu chuẩn (Không tính OT)'),
    ], string='Loại quy tắc', default='ot', required=True)
    factor = fields.Float(
        string='Hệ số OT',
        default=1.5,
        required=True,
        help='Hệ số nhân công (1.5, 2.0, 3.0...)'
    )
    warning_msg = fields.Text(
        string='Thông báo cảnh báo',
        help='Câu thông báo cảnh báo hiển thị cho nhân viên nếu chọn vào khung giờ này'
    )
    company_id = fields.Many2one('res.company', string='Công ty', default=lambda self: self.env.company)
    active = fields.Boolean(string='Đang áp dụng', default=True)
