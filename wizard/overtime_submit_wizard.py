# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

class OvertimeSubmitWizard(models.TransientModel):
    _name = 'sg3d.ot.submit.wizard'
    _description = 'Xác nhận Gửi duyệt OT'

    overtime_request_id = fields.Many2one(
        'sg3d.overtime.request',
        string='Phiếu OT',
        required=True,
        readonly=True
    )
    employee_id = fields.Many2one(
        'hr.employee',
        string='Nhân viên',
        related='overtime_request_id.employee_id',
        readonly=True
    )
    project_id = fields.Many2one(
        'project.project',
        string='Dự án',
        related='overtime_request_id.project_id',
        readonly=True
    )
    task_id = fields.Many2one(
        'project.task',
        string='Công việc',
        related='overtime_request_id.task_id',
        readonly=True
    )
    
    date_start = fields.Datetime(
        string='Thời gian bắt đầu',
        related='overtime_request_id.date_start',
        readonly=True
    )
    date_end = fields.Datetime(
        string='Thời gian kết thúc',
        related='overtime_request_id.date_end',
        readonly=True
    )
    hours = fields.Float(
        string='Tổng số giờ OT',
        related='overtime_request_id.hours',
        readonly=True
    )
    factor = fields.Float(
        string='Hệ số OT',
        related='overtime_request_id.factor',
        readonly=True
    )
    
    hours_1_5 = fields.Float(
        string='Giờ Hệ số 1.5',
        related='overtime_request_id.hours_1_5',
        readonly=True
    )
    hours_2_0 = fields.Float(
        string='Giờ Hệ số 2.0',
        related='overtime_request_id.hours_2_0',
        readonly=True
    )
    hours_3_0 = fields.Float(
        string='Giờ Hệ số 3.0',
        related='overtime_request_id.hours_3_0',
        readonly=True
    )
    
    approver_id = fields.Many2one(
        'res.users',
        string='Người duyệt Cấp 1',
        related='overtime_request_id.approver_id',
        readonly=True
    )
    hr_approver_id = fields.Many2one(
        'res.users',
        string='HR duyệt Cấp 2',
        related='overtime_request_id.hr_approver_id',
        readonly=True
    )
    task_result = fields.Html(
        string='Kết quả công việc đã nhập',
        related='overtime_request_id.task_result',
        readonly=True
    )

    def action_confirm_submit(self):
        self.ensure_one()
        return self.overtime_request_id.action_submit_do()
