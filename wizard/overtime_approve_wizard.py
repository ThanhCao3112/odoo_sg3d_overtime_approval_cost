# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.exceptions import UserError, ValidationError


class OvertimeApproveWizard(models.TransientModel):
    _name = 'sg3d.ot.approve.wizard'
    _description = 'Wizard duyệt Yêu cầu OT'

    overtime_request_id = fields.Many2one('sg3d.overtime.request', string='Yêu cầu OT', required=True, readonly=True)
    original_hours = fields.Float(string='Giờ đề xuất gốc', required=True, readonly=True)
    approved_hours = fields.Float(string='Giờ duyệt thực tế', required=True)
    reason = fields.Text(string='Ghi chú (Bắt buộc nếu chỉnh giờ)')

    def action_confirm_approve(self):
        self.ensure_one()
        
        if self.approved_hours <= 0:
            raise ValidationError(_('Số giờ duyệt phải lớn hơn 0. Nếu bạn muốn từ chối Phiếu OT này, vui lòng hủy Popup này và bấm nút "Từ chối".'))

        if self.approved_hours > self.original_hours:
            raise ValidationError(_('Số giờ được duyệt (%(approved)s giờ) không thể lớn hơn Số giờ đề xuất gốc (%(original)s giờ). Nếu nhân viên làm thêm nhiều hơn, vui lòng yêu cầu nhân viên tạo phiếu OT bổ sung.', approved=self.approved_hours, original=self.original_hours))
            
        if self.approved_hours != self.original_hours and (not self.reason or not self.reason.strip()):
            raise ValidationError(_('Số giờ được duyệt (%(approved)s) khác với Số giờ đề xuất gốc (%(original)s). Vui lòng điền Ghi chú để giải thích lý do.', approved=self.approved_hours, original=self.original_hours))
            
        # Gọi hàm phê duyệt ở class chính
        self.overtime_request_id.approve_with_hours(self.approved_hours, self.reason and self.reason.strip() or False)
        
        return {'type': 'ir.actions.act_window_close'}
