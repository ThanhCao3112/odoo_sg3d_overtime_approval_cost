# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

class OvertimeRequest(models.Model):
    _name = 'sg3d.overtime.request'
    _description = 'Yêu cầu Tăng ca'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Mã OT', required=True, copy=False, readonly=True, index=True, default=lambda self: _('New'))
    employee_id = fields.Many2one('hr.employee', string='Nhân viên', required=True, default=lambda self: self.env.user.employee_id)
    project_id = fields.Many2one('project.project', string='Dự án', required=True)
    task_id = fields.Many2one('project.task', string='Công việc', required=True, domain="[('project_id', '=', project_id)]")
    
    date_start = fields.Datetime(string='Bắt đầu', required=True)
    date_end = fields.Datetime(string='Kết thúc', required=True)
    hours = fields.Float(string='Thời lượng (Giờ)', compute='_compute_hours', store=True, readonly=False)
    
    factor = fields.Float(string='Hệ số OT', required=True, default=1.5, help='Ngày thường: 1.5, T7/CN: 2.0, Ngày lễ: 3.0')
    hourly_cost_at_time = fields.Float(string='Lương OT / Giờ (Freeze)', readonly=True, tracking=True, help='Ghi nhận cứng mức lương/giờ lúc tạo hoặc sửa OT.')
    overtime_cost = fields.Float(string='Tổng Chi phí OT', compute='_compute_overtime_cost', store=True)

    state = fields.Selection([
        ('draft', 'Mới tạo'),
        ('to_approve', 'Chờ duyệt Cấp 1'),
        ('manager_approved', 'Quản lý đã duyệt'),
        ('approved', 'Đã duyệt'),
        ('rejected', 'Từ chối')
    ], string='Trạng thái', default='draft', tracking=True)

    approver_id = fields.Many2one('res.users', string='Người duyệt (Cấp 1)')
    hr_approver_id = fields.Many2one('res.users', string='HR duyệt (Cấp 2)')
    
    # Tracking fields
    reject_reason = fields.Text(string='Lý do từ chối', tracking=True)
    rejected_by_id = fields.Many2one('res.users', string='Người từ chối', readonly=True, tracking=True)
    rejected_stage = fields.Selection([
        ('manager', 'Từ chối ở Cấp 1'),
        ('hr', 'Từ chối ở Cấp 2'),
    ], string='Cấp từ chối', readonly=True, tracking=True)
    manager_approved_at = fields.Datetime(string='Thời gian Cấp 1 duyệt', readonly=True)
    hr_approved_at = fields.Datetime(string='Thời gian Cấp 2 duyệt', readonly=True)
    timesheet_line_id = fields.Many2one('account.analytic.line', string='Dòng Timesheet OT', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('sg3d.overtime.request') or _('New')
            # Lấy hourly cost ngay lúc tạo
            if 'employee_id' in vals:
                emp = self.env['hr.employee'].browse(vals['employee_id'])
                vals['hourly_cost_at_time'] = emp.hourly_cost if hasattr(emp, 'hourly_cost') else 0.0
        return super(OvertimeRequest, self).create(vals_list)

    def write(self, vals):
        res = super(OvertimeRequest, self).write(vals)
        # Nếu có thay đổi thông tin quan trọng mà bản ghi đã approved -> reset & lấy lại hourly cost
        important_fields = ['employee_id', 'date_start', 'date_end', 'hours', 'factor', 'project_id', 'task_id']
        if any(f in vals for f in important_fields):
            for rec in self:
                if rec.state == 'approved':
                    rec._remove_ot_timesheet_line()
                    rec.state = 'to_approve'
                # Cập nhật lại hourly_cost
                if 'employee_id' in vals or not rec.hourly_cost_at_time:
                    rec.hourly_cost_at_time = rec.employee_id.hourly_cost if hasattr(rec.employee_id, 'hourly_cost') else 0.0
        return res

    @api.depends('date_start', 'date_end')
    def _compute_hours(self):
        for rec in self:
            if rec.date_start and rec.date_end:
                diff = rec.date_end - rec.date_start
                rec.hours = diff.total_seconds() / 3600.0
            else:
                rec.hours = 0.0

    @api.constrains('hours', 'date_start', 'date_end')
    def _check_duration(self):
        for rec in self:
            if rec.date_start and rec.date_end and rec.date_start >= rec.date_end:
                raise ValidationError(_("Ngày bắt đầu phải trước ngày kết thúc."))
            if rec.hours > 24.0:
                raise ValidationError(_("Không thể tăng ca quá 24 giờ trong một phiên. (Cố tình nhập lỗi?)"))

    @api.depends('hours', 'factor', 'hourly_cost_at_time', 'state')
    def _compute_overtime_cost(self):
        for rec in self:
            if rec.state == 'approved':
                rec.overtime_cost = rec.hours * rec.hourly_cost_at_time * rec.factor
            else:
                rec.overtime_cost = 0.0

    def action_submit(self):
        for rec in self:
            if not rec.employee_id:
                raise UserError(_('Bản ghi chưa gán Nhân viên.'))
            if rec.hours <= 0:
                raise ValidationError(_('Số giờ OT phải lớn hơn 0.'))
            if not rec.project_id or not rec.task_id:
                raise ValidationError(_('Vui lòng chọn đầy đủ Dự án và Công việc trước khi gửi duyệt.'))
            
            # Logic fallback tìm người duyệt
            manager_user = rec.employee_id.parent_id.user_id
            if not manager_user:
                manager_user = rec.employee_id.department_id.manager_id.user_id
            
            # Tìm HR Manager từ group quyền
            hr_group = self.env.ref('hr.group_hr_manager', raise_if_not_found=False)
            hr_users = hr_group.user_ids if hr_group else self.env['res.users']
            hr_users = hr_users.filtered(lambda u: u.active and not u.share)
            hr_user = hr_users[0] if hr_users else False

            approver = rec.approver_id or manager_user
            hr_approver = rec.hr_approver_id or hr_user

            if not approver or not hr_approver:
                raise ValidationError(_('Hệ thống không tìm thấy Người quản lý trực tiếp hoặc HR Manager để duyệt OT này. Vui lòng thiết lập thủ công hoặc báo HR.'))
            
            rec.write({
                'state': 'to_approve',
                'approver_id': approver.id,
                'hr_approver_id': hr_approver.id,
                'reject_reason': False,
                'rejected_by_id': False,
                'rejected_stage': False,
                'manager_approved_at': False,
                'hr_approved_at': False,
            })

    def action_approve_manager(self):
        """ Duyệt Cấp 1: Manager duyệt, chuyển sang manager_approved state """
        for rec in self:
            if rec.state != 'to_approve':
                raise UserError(_("Chỉ OT đang chờ duyệt Cấp 1 mới được duyệt."))
            if self.env.user != rec.approver_id and not self.env.is_admin():
                raise UserError(_("Chỉ Quản lý (Cấp 1) mới được duyệt vòng này."))
            
            rec.write({
                'state': 'manager_approved',
                'manager_approved_at': fields.Datetime.now(),
                'reject_reason': False,
            })

    def action_approve_hr(self):
        """ Duyệt Cấp 2: HR duyệt, chuyển sang approved state và sinh Timesheet """
        for rec in self:
            if rec.state != 'manager_approved':
                raise UserError(_("OT phải được Quản lý duyệt trước khi HR có thể duyệt."))
            if self.env.user != rec.hr_approver_id and not self.env.is_admin():
                raise UserError(_("Chỉ HR Manager mới được duyệt vòng cuối."))
            
            rec.write({
                'state': 'approved',
                'hr_approved_at': fields.Datetime.now(),
                'reject_reason': False,
            })
            rec._generate_timesheet()

    def action_reject(self):
        """Mở wizard bắt buộc nhập lý do từ chối."""
        self.ensure_one()
        return {
            'name': _('Từ chối yêu cầu OT'),
            'type': 'ir.actions.act_window',
            'res_model': 'sg3d.ot.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_overtime_request_id': self.id,
            },
        }

    def reject_with_reason(self, reason):
        """Thực hiện từ chối với lý do, kiểm tra đúng người duyệt theo từng cấp."""
        for rec in self:
            if rec.state not in ('to_approve', 'manager_approved'):
                raise UserError(_('Chỉ có thể từ chối OT đang chờ duyệt.'))

            if rec.state == 'to_approve':
                if self.env.user != rec.approver_id and not self.env.is_admin():
                    raise UserError(_('Chỉ Quản lý (Cấp 1) mới được từ chối ở bước này.'))
                stage = 'manager'
            else:
                if self.env.user != rec.hr_approver_id and not self.env.is_admin():
                    raise UserError(_('Chỉ HR Manager mới được từ chối ở bước này.'))
                stage = 'hr'

            rec.write({
                'state': 'rejected',
                'reject_reason': reason,
                'rejected_by_id': self.env.user.id,
                'rejected_stage': stage,
            })
            rec._remove_ot_timesheet_line()

    def action_draft(self):
        """ Reset về draft để sửa và gửi lại """
        self._remove_ot_timesheet_line()
        self.write({
            'state': 'draft',
            'reject_reason': False,
            'rejected_by_id': False,
            'rejected_stage': False,
            'manager_approved_at': False,
            'hr_approved_at': False,
        })

    def _compute_ot_amount(self):
        self.ensure_one()
        return (self.hourly_cost_at_time or 0.0) * (self.hours or 0.0) * (self.factor or 1.0)

    def _remove_ot_timesheet_line(self):
        timesheet_env = self.env['account.analytic.line']
        for rec in self:
            line = rec.timesheet_line_id
            if not line:
                line = timesheet_env.search([('overtime_request_id', '=', rec.id)], limit=1)
            if line:
                line.sudo().unlink()
                rec.timesheet_line_id = False

    def _generate_timesheet(self):
        """ Tự động sinh Timesheet account.analytic.line """
        timesheet_env = self.env['account.analytic.line']
        for rec in self:
            timesheet_user = rec.employee_id.user_id or rec.create_uid or self.env.user
            # Tạo tên ổn định cho dòng timesheet OT, tránh trùng khi mã OT còn là "New"
            line_name = f'OT: {rec.name}' if rec.name and rec.name != _('New') else f'OT: #{rec.id}'
            total_ot_cost = rec._compute_ot_amount()

            # Check nếu đã có dòng timesheet cho chính OT này để tránh duplicate
            existing = rec.timesheet_line_id
            if not existing:
                existing = timesheet_env.search([
                    ('overtime_request_id', '=', rec.id),
                ], limit=1)
            if not existing:
                line = timesheet_env.sudo().create({
                    'name': line_name,
                    'project_id': rec.project_id.id,
                    'task_id': rec.task_id.id,
                    'employee_id': rec.employee_id.id,
                    'user_id': timesheet_user.id,
                    'unit_amount': rec.hours,
                    'date': rec.date_start.date(),
                    'amount': -total_ot_cost,
                    'is_overtime': True,
                    'overtime_request_id': rec.id,
                    'ot_factor': rec.factor,
                    'ot_base_cost': (rec.hourly_cost_at_time or 0.0) * (rec.hours or 0.0),
                    'ot_total_cost': total_ot_cost,
                    # 'account_id': rec.project_id.analytic_account_id.id # Tuỳ thuộc Odoo Version
                })
                rec.timesheet_line_id = line.id
            else:
                existing.sudo().write({
                    'name': line_name,
                    'user_id': timesheet_user.id,
                    'unit_amount': rec.hours,
                    'date': rec.date_start.date(),
                    'amount': -total_ot_cost,
                    'is_overtime': True,
                    'overtime_request_id': rec.id,
                    'ot_factor': rec.factor,
                    'ot_base_cost': (rec.hourly_cost_at_time or 0.0) * (rec.hours or 0.0),
                    'ot_total_cost': total_ot_cost,
                })
                rec.timesheet_line_id = existing.id
