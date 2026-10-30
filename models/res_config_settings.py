# -*- coding: utf-8 -*-
from odoo import fields, models

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    sg3d_ot_payroll_cycle_day = fields.Integer(
        string='Ngày bắt đầu chu kỳ lương',
        config_parameter='sg3d_ot.payroll_cycle_day',
        default=26,
        help="Ngày bắt đầu chu kỳ lương (mặc định là 26). Dùng để tính đơn giá giờ OT."
    )
