# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.exceptions import ValidationError


class OvertimeRejectWizard(models.TransientModel):
    _name = 'sg3d.ot.reject.wizard'
    _description = 'Wizard từ chối OT'

    overtime_request_id = fields.Many2one('sg3d.overtime.request', string='Yêu cầu OT', required=True, readonly=True)
    reason = fields.Text(string='Lý do từ chối', required=True)

    def action_confirm_reject(self):
        self.ensure_one()
        if not self.reason or not self.reason.strip():
            raise ValidationError(_('Vui lòng nhập lý do từ chối.'))
        self.overtime_request_id.reject_with_reason(self.reason.strip())
        return {'type': 'ir.actions.act_window_close'}
