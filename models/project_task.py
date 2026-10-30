# -*- coding: utf-8 -*-
from odoo import models, fields, api

class ProjectTask(models.Model):
    _inherit = 'project.task'

    x_starglobal_result = fields.Html(
        string='Kết quả',
        help="Nội dung kết quả công việc."
    )

    # Trường compute store=True lấy tổng OT để tối ưu load cho Gantt
    total_ot_hours_approved = fields.Float(
        string='Tổng giờ OT đã duyệt',
        compute='_compute_overtime_hours',
        store=True,
        help="Tổng thời lượng OT đã được duyệt."
    )
    
    total_ot_hours_pending = fields.Float(
        string='Tổng giờ OT chờ duyệt',
        compute='_compute_overtime_hours',
        store=True,
        help="Tổng thời lượng OT đang chờ được duyệt."
    )

    # Cần depends vào bảng overtime, nhưng Odoo API depends ko hỗ trợ xuyên model bảng con không khóa ngoại trực tiếp tốt (nếu không có One2many field).
    # Vậy nên ta sẽ gán One2many field cho dễ depends.
    overtime_request_ids = fields.One2many(
        'sg3d.overtime.request', 'task_id', string='Overtime Requests'
    )

    @api.depends('overtime_request_ids.hours', 'overtime_request_ids.approved_hours', 'overtime_request_ids.state')
    def _compute_overtime_hours(self):
        for task in self:
            approved_hours = 0.0
            pending_hours = 0.0
            for ot in task.overtime_request_ids:
                if ot.state == 'approved':
                    approved_hours += ot.approved_hours
                elif ot.state in ('to_approve', 'manager_approved'):
                    pending_hours += ot.hours
            
            task.total_ot_hours_approved = approved_hours
            task.total_ot_hours_pending = pending_hours
