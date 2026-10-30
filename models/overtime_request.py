# -*- coding: utf-8 -*-
import logging
import pytz
import datetime
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import html2plaintext

_logger = logging.getLogger(__name__)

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
    hours = fields.Float(string='Giờ đề xuất', compute='_compute_hours', store=True, readonly=True)
    approved_hours = fields.Float(string='Giờ duyệt', tracking=True)
    manager_note = fields.Text(string='Ghi chú duyệt', tracking=True)
    
    is_holiday = fields.Boolean(string='Ngày Lễ / Tết (Hệ số 3.0)', default=False, tracking=True, help='Đánh dấu nếu ca OT diễn ra vào ngày nghỉ Lễ/Tết theo quy định.')
    factor = fields.Float(string='Hệ số OT', compute='_compute_factor', store=True, readonly=True, help='Hệ số OT bình quân tính từ bảng chi tiết khung giờ.')
    hourly_cost_at_time = fields.Float(string='Lương OT / Giờ (Freeze)', readonly=True, tracking=True, help='Ghi nhận cứng mức lương/giờ lúc tạo hoặc sửa OT.')
    overtime_cost = fields.Float(string='Tổng Chi phí OT', compute='_compute_overtime_cost', store=True)

    # Bảng chi tiết phân tách từng khung giờ và hệ số (1.5, 2.0, 3.0)
    line_ids = fields.One2many('sg3d.overtime.request.line', 'request_id', string='Chi tiết phân bổ khung giờ & Hệ số OT')
    hours_1_5 = fields.Float(string='Giờ (Hệ số 1.5)', compute='_compute_factor_hours', store=True)
    hours_2_0 = fields.Float(string='Giờ (Hệ số 2.0)', compute='_compute_factor_hours', store=True)
    hours_3_0 = fields.Float(string='Giờ (Hệ số 3.0)', compute='_compute_factor_hours', store=True)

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

    # Lấy kết quả công việc từ tab "Kết quả" của task (x_starglobal_result - Studio field), cho phép nhập/sửa 2 chiều
    task_result = fields.Html(
        string='Kết quả công việc',
        related='task_id.x_starglobal_result',
        readonly=False,
        store=False,
    )

    @api.depends('name', 'employee_id.name', 'project_id.name', 'task_id.name', 'hours')
    def _compute_display_name(self):
        for rec in self:
            name = rec.name or 'New'
            if rec.employee_id:
                name += f" - {rec.employee_id.name}"
            if rec.project_id:
                name += f" - {rec.project_id.name}"
            if rec.task_id:
                name += f" - {rec.task_id.name}"
            if rec.hours:
                name += f" ({rec.hours}h)"
            rec.display_name = name

    def name_get(self):
        result = []
        for rec in self:
            name = rec.name or 'New'
            if rec.employee_id:
                name += f" - {rec.employee_id.name}"
            if rec.project_id:
                name += f" - {rec.project_id.name}"
            if rec.task_id:
                name += f" - {rec.task_id.name}"
            if rec.hours:
                name += f" ({rec.hours}h)"
            result.append((rec.id, name))
        return result

    def action_delete_ot(self):
        self.ensure_one()
        self.unlink()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Thành công'),
                'message': _('Đã xóa phiếu OT thành công!'),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }

    def unlink(self):
        """Chống xóa các bản ghi đã duyệt hoặc đang trong luồng phê duyệt (trừ Admin, Draft, To_Approve, Rejected)."""
        for rec in self:
            if rec.state not in ('draft', 'rejected', 'to_approve') and not self.env.is_admin():
                raise UserError(_("Bạn chỉ có thể xóa yêu cầu OT ở trạng thái 'Mới tạo', 'Chờ duyệt Cấp 1' hoặc 'Từ chối'."))
            rec._remove_ot_timesheet_line()
        return super(OvertimeRequest, self).unlink()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('sg3d.overtime.request') or _('New')
            if 'employee_id' in vals:
                emp = self.env['hr.employee'].browse(vals['employee_id'])
                vals['hourly_cost_at_time'] = emp.sudo().hourly_cost if 'hourly_cost' in emp._fields else 0.0
        records = super(OvertimeRequest, self).create(vals_list)
        for rec in records:
            if rec.date_start and rec.date_end:
                rec._sync_split_lines()
        return records

    def write(self, vals):
        important_fields = ['employee_id', 'date_start', 'date_end', 'project_id', 'task_id', 'is_holiday']
        date_fields_changed = bool({'date_start', 'date_end', 'is_holiday'}.intersection(vals.keys()))

        # Ngăn chặn nhân viên tự ý sửa khi phiếu đã gửi duyệt (trừ admin hoặc các trường thuộc luồng phê duyệt)
        if any(f in vals for f in important_fields) and not self.env.is_admin():
            for rec in self:
                if rec.state in ('to_approve', 'manager_approved', 'approved'):
                    allowed_writes = {'approved_hours', 'manager_note', 'state', 'manager_approved_at', 'hr_approved_at', 'reject_reason', 'rejected_by_id', 'rejected_stage', 'timesheet_line_id'}
                    forbidden_fields = set(vals.keys()) - allowed_writes
                    if forbidden_fields:
                        raise UserError(_("Phiếu OT '%s' đang trong luồng phê duyệt hoặc đã duyệt, không thể chỉnh sửa thông tin ca làm việc. Vui lòng bấm 'Hủy gửi & Về nháp' nếu muốn điều chỉnh.") % rec.name)

        res = super(OvertimeRequest, self).write(vals)

        # Tự động đồng bộ lại line_ids nếu date_start, date_end hoặc is_holiday thay đổi
        if date_fields_changed:
            for rec in self:
                rec._sync_split_lines()

        if any(f in vals for f in important_fields):
            for rec in self:
                if rec.state == 'approved' and not vals.get('state'):
                    rec._remove_ot_timesheet_line()
                    rec.state = 'to_approve'
                if 'employee_id' in vals or not rec.hourly_cost_at_time or rec.hourly_cost_at_time <= 0:
                    rec.hourly_cost_at_time = rec.employee_id.sudo().hourly_cost if 'hourly_cost' in rec.employee_id._fields else 0.0
        return res

    def _get_user_tz(self):
        """Lấy timezone của user, fallback 'Asia/Ho_Chi_Minh'."""
        tz_name = self.env.user.tz or self.env.context.get('tz') or 'Asia/Ho_Chi_Minh'
        try:
            return pytz.timezone(tz_name)
        except Exception:
            return pytz.timezone('Asia/Ho_Chi_Minh')

    def _compute_split_lines(self, date_start, date_end, is_holiday=False):
        """
        Phân tách khoảng thời gian [date_start, date_end] thành các phân đoạn theo khung giờ của sg3d.overtime.factor.rule.
        Trả về danh sách dict: [{'name': ..., 'date_from': ..., 'date_to': ..., 'hours': ..., 'factor': ..., 'rule_id': ..., 'is_work_hour': ..., 'warning_msg': ...}]
        """
        if not date_start or not date_end or date_start >= date_end:
            return []

        user_tz = self._get_user_tz()
        start_local = pytz.utc.localize(date_start).astimezone(user_tz)
        end_local = pytz.utc.localize(date_end).astimezone(user_tz)

        rules = self.env['sg3d.overtime.factor.rule'].search([('active', '=', True)], order='sequence, id')

        cut_points = set()
        cut_points.add(start_local)
        cut_points.add(end_local)

        rule_hours = set()
        for r in rules:
            rule_hours.add(r.hour_from)
            rule_hours.add(r.hour_to)
        rule_hours.add(0.0)
        rule_hours.add(24.0)

        curr_date = start_local.date()
        while curr_date <= end_local.date():
            for h in rule_hours:
                hr = int(h)
                mn = int(round((h - hr) * 60))
                if h == 24.0:
                    next_day = curr_date + datetime.timedelta(days=1)
                    dt_cut = user_tz.localize(datetime.datetime.combine(next_day, datetime.time(0, 0)))
                else:
                    dt_cut = user_tz.localize(datetime.datetime.combine(curr_date, datetime.time(hr, mn)))

                if start_local < dt_cut < end_local:
                    cut_points.add(dt_cut)
            curr_date += datetime.timedelta(days=1)

        sorted_points = sorted(list(cut_points))
        lines_data = []

        day_names = {
            0: 'Thứ 2',
            1: 'Thứ 3',
            2: 'Thứ 4',
            3: 'Thứ 5',
            4: 'Thứ 6',
            5: 'Thứ 7',
            6: 'Chủ Nhật',
        }

        for i in range(len(sorted_points) - 1):
            p_start = sorted_points[i]
            p_end = sorted_points[i + 1]
            duration = (p_end - p_start).total_seconds() / 3600.0
            if duration <= 0.001:
                continue

            wday = p_start.weekday()
            mid_point = p_start + (p_end - p_start) / 2
            mid_hour = mid_point.hour + mid_point.minute / 60.0

            matched_rule = None
            if is_holiday:
                matched_rule = rules.filtered(lambda r: r.day_type == 'holiday')[:1]

            if not matched_rule:
                for r in rules:
                    if r.day_type == 'holiday':
                        continue
                    day_match = (
                        (r.day_type == 'weekday' and wday in (0, 1, 2, 3, 4)) or
                        (r.day_type == 'saturday' and wday == 5) or
                        (r.day_type == 'sunday' and wday == 6)
                    )
                    if day_match and (r.hour_from <= mid_hour < r.hour_to or (r.hour_to == 24.0 and r.hour_from <= mid_hour <= 24.0)):
                        matched_rule = r
                        break

            factor_val = matched_rule.factor if matched_rule else (2.0 if wday in (5, 6) else 1.5)
            is_work_hr = (matched_rule.rule_type == 'work_hour') if matched_rule else False
            w_msg = matched_rule.warning_msg if matched_rule else False
            rule_id_val = matched_rule.id if matched_rule else False

            p_start_utc = p_start.astimezone(pytz.utc).replace(tzinfo=None)
            p_end_utc = p_end.astimezone(pytz.utc).replace(tzinfo=None)

            day_label = day_names.get(wday, 'Ngày')
            time_label = f"{day_label} ({p_start.strftime('%H:%M')} - {p_end.strftime('%H:%M')})"
            type_label = "Giờ hành chính" if is_work_hr else f"Hệ số {factor_val}"
            name_desc = f"{time_label}: {duration:.2f}h ({type_label})"

            lines_data.append({
                'name': name_desc,
                'date_from': p_start_utc,
                'date_to': p_end_utc,
                'hours': round(duration, 2),
                'factor': factor_val,
                'rule_id': rule_id_val,
                'is_work_hour': is_work_hr,
                'warning_msg': w_msg,
            })

        return lines_data

    def _sync_split_lines(self):
        """Đồng bộ tạo dòng line_ids từ date_start và date_end."""
        for rec in self:
            if rec.date_start and rec.date_end:
                split_lines = rec._compute_split_lines(rec.date_start, rec.date_end, rec.is_holiday)
                valid_lines = [l for l in split_lines if not l.get('is_work_hour')]
                # Xóa sạch các dòng cũ trong DB để tránh rác / kẹt số giờ cũ
                rec.line_ids.unlink()
                # Tạo các dòng mới chuẩn xác
                line_vals = [{
                    'request_id': rec.id,
                    'name': l['name'],
                    'date_from': l['date_from'],
                    'date_to': l['date_to'],
                    'hours': l['hours'],
                    'factor': l['factor'],
                    'rule_id': l.get('rule_id'),
                } for l in valid_lines]
                if line_vals:
                    self.env['sg3d.overtime.request.line'].create(line_vals)

    @api.onchange('date_start', 'date_end', 'is_holiday')
    def _onchange_dates_split_lines(self):
        """Tự động phân tách số giờ theo khung giờ & gợi ý hệ số khi thay đổi ngày giờ."""
        if self.date_start and self.date_end:
            if self.date_start >= self.date_end:
                return {'warning': {'title': _('Lỗi thời gian'), 'message': _('Ngày bắt đầu phải trước ngày kết thúc.')}}

            diff_hours = (self.date_end - self.date_start).total_seconds() / 3600.0
            if diff_hours > 24.0:
                return {'warning': {'title': _('Cảnh báo thời lượng'), 'message': _('Không thể tạo yêu cầu làm thêm giờ quá 24 giờ trong một phiên.')}}

            split_lines = self._compute_split_lines(self.date_start, self.date_end, self.is_holiday)
            
            # Kiểm tra xem có khung giờ hành chính (như 08:00 - 12:00 sáng Thứ 7) không
            work_hour_warnings = [
                l['warning_msg'] or _('Thời gian đã chọn chứa khung giờ làm việc tiêu chuẩn, không được tính tăng ca.')
                for l in split_lines if l.get('is_work_hour')
            ]

            valid_lines = [l for l in split_lines if not l.get('is_work_hour')]
            
            # Cập nhật line_ids
            self.line_ids = [(5, 0, 0)] + [(0, 0, {
                'name': l['name'],
                'date_from': l['date_from'],
                'date_to': l['date_to'],
                'hours': l['hours'],
                'factor': l['factor'],
                'rule_id': l.get('rule_id'),
            }) for l in valid_lines]

            total_h = sum(l['hours'] for l in valid_lines)
            if total_h > 0:
                self.hours = round(total_h, 2)
                weighted_factor = sum(l['hours'] * l['factor'] for l in valid_lines) / total_h
                self.factor = round(weighted_factor, 2)
            else:
                self.hours = 0.0
                self.factor = 1.5

            if work_hour_warnings:
                unique_warnings = list(set(work_hour_warnings))
                return {
                    'warning': {
                        'title': _('Lưu ý Khung Giờ Làm Việc'),
                        'message': '\n\n'.join(unique_warnings) + _('\n\nVui lòng điều chỉnh lại giờ bắt đầu/kết thúc để không bao gồm giờ làm việc hành chính.'),
                    }
                }

    @api.depends('line_ids.hours', 'line_ids.factor', 'date_start', 'date_end')
    def _compute_hours(self):
        for rec in self:
            if rec.line_ids:
                rec.hours = round(sum(rec.line_ids.mapped('hours')), 2)
            elif rec.date_start and rec.date_end:
                diff = rec.date_end - rec.date_start
                rec.hours = round(diff.total_seconds() / 3600.0, 2)
            else:
                rec.hours = 0.0

    @api.depends('line_ids.hours', 'line_ids.factor', 'date_start', 'date_end', 'is_holiday')
    def _compute_factor(self):
        for rec in self:
            if rec.line_ids:
                total_h = sum(rec.line_ids.mapped('hours'))
                if total_h > 0:
                    weighted = sum(l.hours * l.factor for l in rec.line_ids)
                    rec.factor = round(weighted / total_h, 2)
                else:
                    rec.factor = 1.5
            elif rec.date_start:
                user_tz = rec._get_user_tz()
                try:
                    start_dt = pytz.utc.localize(rec.date_start).astimezone(user_tz)
                except Exception:
                    start_dt = rec.date_start
                wday = start_dt.weekday()
                if rec.is_holiday:
                    rec.factor = 3.0
                elif wday in (5, 6):
                    rec.factor = 2.0
                else:
                    rec.factor = 1.5
            else:
                rec.factor = 1.5

    @api.depends('line_ids.hours', 'line_ids.factor')
    def _compute_factor_hours(self):
        for rec in self:
            rec.hours_1_5 = round(sum(rec.line_ids.filtered(lambda l: abs(l.factor - 1.5) < 0.01).mapped('hours')), 2)
            rec.hours_2_0 = round(sum(rec.line_ids.filtered(lambda l: abs(l.factor - 2.0) < 0.01).mapped('hours')), 2)
            rec.hours_3_0 = round(sum(rec.line_ids.filtered(lambda l: abs(l.factor - 3.0) < 0.01).mapped('hours')), 2)

    @api.constrains('hours', 'date_start', 'date_end')
    def _check_duration(self):
        for rec in self:
            if rec.date_start and rec.date_end and rec.date_start >= rec.date_end:
                raise ValidationError(_("Ngày bắt đầu phải trước ngày kết thúc."))
            if rec.hours > 24.0:
                raise ValidationError(_("Không thể tăng ca quá 24 giờ trong một phiên. (Vui lòng tách phiếu theo ngày nếu làm việc liên tục)."))

    @api.depends('approved_hours', 'hours', 'factor', 'hourly_cost_at_time', 'state', 'line_ids.cost', 'line_ids.hours', 'line_ids.factor', 'line_ids.approved_cost')
    def _compute_overtime_cost(self):
        for rec in self:
            if rec.state == 'approved':
                hourly_cost = rec.hourly_cost_at_time or (rec.employee_id.sudo().hourly_cost if 'hourly_cost' in rec.employee_id._fields else 0.0)
                if not rec.hourly_cost_at_time and hourly_cost:
                    rec.hourly_cost_at_time = hourly_cost
                    
                approved_h = rec.approved_hours if rec.approved_hours is not None and rec.approved_hours > 0 else rec.hours
                
                if rec.line_ids and rec.hours > 0:
                    ratio = approved_h / rec.hours
                    rec.overtime_cost = round(sum(rec.line_ids.mapped('cost')) * ratio, 2)
                else:
                    rec.overtime_cost = round(approved_h * (rec.factor or 1.0) * hourly_cost, 2)
            else:
                rec.overtime_cost = 0.0

    @api.onchange('employee_id')
    def _onchange_employee_id_approvers(self):
        """Tự động gợi ý người duyệt khi đổi nhân viên."""
        if self.employee_id:
            self.approver_id = self.employee_id.parent_id.user_id or False
            hr_group = self.env.ref('hr.group_hr_manager', raise_if_not_found=False)
            if hr_group:
                hr_users = hr_group.user_ids.filtered(lambda u: u.active and not u.share and u.login != 'admin')
                if len(hr_users) == 1:
                    self.hr_approver_id = hr_users[0]
                else:
                    self.hr_approver_id = False
        else:
            self.approver_id = False
            self.hr_approver_id = False

    def _send_ot_email(self, template_xmlid, extra_email_to=None):
        """Gửi email OT qua postcommit hook."""
        self.ensure_one()
        template = self.env.ref(template_xmlid, raise_if_not_found=False)
        if not template:
            _logger.warning("OT email: template %s not found", template_xmlid)
            return

        db_name = self.env.cr.dbname
        uid = self.env.uid
        rec_id = self.id
        tmpl_id = template.id
        mail_values = {'email_cc': extra_email_to} if extra_email_to else {}

        def _send():
            try:
                from odoo.orm.registry import Registry
                import odoo.api as odoo_api
                registry = Registry(db_name)
                with registry.cursor() as new_cr:
                    env = odoo_api.Environment(new_cr, uid, {})
                    tmpl = env['mail.template'].browse(tmpl_id)
                    rec = env['sg3d.overtime.request'].browse(rec_id)
                    
                    dynamic_mail_values = dict(mail_values)
                    if 'submit_to_approver' in template_xmlid and rec.approver_id:
                        dynamic_mail_values['email_to'] = rec.approver_id.partner_id.email
                    elif 'manager_approved_to_hr' in template_xmlid and rec.hr_approver_id:
                        dynamic_mail_values['email_to'] = rec.hr_approver_id.partner_id.email
                    elif 'employee' in template_xmlid and rec.employee_id:
                        dynamic_mail_values['email_to'] = rec.employee_id.work_email

                    tmpl.send_mail(
                        rec_id,
                        force_send=True,
                        email_values=dynamic_mail_values,
                    )
                    _logger.info("OT email queued: template=%s rec_id=%s, to=%s", template_xmlid, rec_id, dynamic_mail_values.get('email_to'))
            except Exception as e:
                _logger.warning(
                    "OT email send failed (template=%s, rec=%s): %s",
                    template_xmlid, rec_id, e
                )

        self.env.cr.postcommit.add(_send)

    def action_submit(self):
        """Kiểm tra điều kiện và mở popup xác nhận gửi duyệt (Wizard) chuyên nghiệp."""
        for rec in self:
            if not rec.employee_id:
                raise UserError(_('Bản ghi chưa gán Nhân viên.'))
            if rec.hours <= 0:
                raise ValidationError(_('Số giờ OT phải lớn hơn 0.'))
            if not rec.project_id or not rec.task_id:
                raise ValidationError(_('Vui lòng chọn đầy đủ Dự án và Công việc trước khi gửi duyệt.'))
            if not rec.approver_id:
                raise ValidationError(_('Vui lòng chọn Người duyệt Cấp 1 trước khi gửi duyệt.'))
            if not rec.hr_approver_id:
                raise ValidationError(_('Vui lòng chọn Người duyệt HR (Cấp 2) trước khi gửi duyệt.'))

            # Ràng buộc 1: Kiểm tra Kết quả công việc
            task_result_text = html2plaintext(rec.task_result or '').strip()
            if not task_result_text:
                raise ValidationError(_('Vui lòng cập nhật đầy đủ nội dung Kết quả công việc (tại tab "Kết quả" trên phiếu OT hoặc trên công việc) trước khi gửi phê duyệt.'))

            # Ràng buộc 2: Kiểm tra khung giờ làm việc tiêu chuẩn (như Sáng Thứ 7 08:00 - 12:00)
            split_lines = rec._compute_split_lines(rec.date_start, rec.date_end, rec.is_holiday)
            work_hour_violations = [
                l['warning_msg'] or _('Thời gian làm việc chứa khung giờ làm việc tiêu chuẩn, không được tính OT.')
                for l in split_lines if l.get('is_work_hour')
            ]
            if work_hour_violations:
                unique_violations = list(set(work_hour_violations))
                raise ValidationError('\n\n'.join(unique_violations) + _('\n\nVui lòng điều chỉnh lại thời gian bắt đầu/kết thúc để chỉ bao gồm khoảng thời gian làm thêm thực tế.'))

            # Tự động cập nhật line_ids nếu chưa có
            if not rec.line_ids and split_lines:
                valid_lines = [l for l in split_lines if not l.get('is_work_hour')]
                rec.line_ids = [(0, 0, {
                    'name': l['name'],
                    'date_from': l['date_from'],
                    'date_to': l['date_to'],
                    'hours': l['hours'],
                    'factor': l['factor'],
                    'rule_id': l.get('rule_id'),
                }) for l in valid_lines]

        if len(self) == 1:
            return {
                'name': _('Xác nhận Gửi duyệt Tăng ca (OT)'),
                'type': 'ir.actions.act_window',
                'res_model': 'sg3d.ot.submit.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_overtime_request_id': self.id,
                },
            }
        else:
            return self.action_submit_do()

    def action_submit_do(self):
        """Thực hiện gửi duyệt chính thức sau khi xác nhận trên Popup."""
        for rec in self:
            rec.write({
                'state': 'to_approve',
                'reject_reason': False,
                'rejected_by_id': False,
                'rejected_stage': False,
                'manager_approved_at': False,
                'hr_approved_at': False,
            })
            if rec.approver_id and rec.approver_id.partner_id.email:
                rec._send_ot_email('sg3d_overtime_approval_cost.email_template_ot_submit_to_approver')
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Đã gửi phê duyệt'),
                'message': _('Yêu cầu tăng ca đã được gửi thành công đến Quản lý cấp 1.'),
                'type': 'success',
                'sticky': False,
            }
        }

    def action_approve_wizard_open(self):
        self.ensure_one()
        if self.state not in ('to_approve', 'manager_approved'):
            raise UserError(_("Phiếu OT phải ở trạng thái chờ duyệt mới có thể gọi pop-up duyệt."))
            
        default_approved = self.hours if self.state == 'to_approve' else self.approved_hours
        
        return {
            'name': _('Phê duyệt Yêu cầu OT'),
            'type': 'ir.actions.act_window',
            'res_model': 'sg3d.ot.approve.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_overtime_request_id': self.id,
                'default_original_hours': self.hours,
                'default_approved_hours': default_approved,
            },
        }

    def action_mass_approve(self):
        for rec in self:
            if rec.state not in ('to_approve', 'manager_approved'):
                raise UserError(_("Phiếu %s không ở trạng thái hợp lệ để duyệt (phải là Chờ duyệt Cấp 1 hoặc Cấp 2).") % rec.name)
            
            if rec.state == 'to_approve':
                if self.env.user != rec.approver_id and not self.env.is_admin():
                    raise UserError(_("Bạn không có thẩm quyền duyệt Cấp 1 đối với phiếu %s.") % rec.name)
            elif rec.state == 'manager_approved':
                if self.env.user != rec.hr_approver_id and not self.env.is_admin():
                    raise UserError(_("Bạn không có thẩm quyền duyệt Cấp 2 đối với phiếu %s.") % rec.name)
                    
        for rec in self:
            hours_to_approve = rec.hours if rec.state == 'to_approve' else rec.approved_hours
            rec.approve_with_hours(hours_to_approve, "Duyệt nhanh hàng loạt")

    def approve_with_hours(self, approved_hours, note):
        for rec in self:
            if rec.state == 'to_approve':
                if self.env.user != rec.approver_id and not self.env.is_admin():
                    raise UserError(_("Chỉ Quản lý (Cấp 1) mới được duyệt vòng này."))
                rec.write({
                    'approved_hours': approved_hours,
                    'manager_note': note,
                    'state': 'manager_approved',
                    'manager_approved_at': fields.Datetime.now(),
                    'reject_reason': False,
                })
                msg = f"<b>Quản lý duyệt cấp 1</b>: {approved_hours} giờ (Đề xuất gốc: {rec.hours} giờ)."
                if note:
                    msg += f"<br/>Ghi chú: {note}"
                rec.message_post(body=msg)
                if rec.hr_approver_id and rec.hr_approver_id.partner_id.email:
                    rec._send_ot_email('sg3d_overtime_approval_cost.email_template_ot_manager_approved_to_hr')

            elif rec.state == 'manager_approved':
                if self.env.user != rec.hr_approver_id and not self.env.is_admin():
                    raise UserError(_("Chỉ HR Manager mới được duyệt vòng cuối."))

                new_note = rec.manager_note or ''
                if note:
                    new_note = f"{new_note}\n[HR]: {note}" if new_note else f"[HR]: {note}"

                rec.write({
                    'approved_hours': approved_hours,
                    'manager_note': new_note,
                    'state': 'approved',
                    'hr_approved_at': fields.Datetime.now(),
                    'reject_reason': False,
                })
                msg = f"<b>HR duyệt cấp 2</b>: Chốt {approved_hours} giờ."
                if note:
                    msg += f"<br/>Ghi chú: {note}"
                rec.message_post(body=msg)
                rec._generate_timesheet()
                if rec.employee_id and rec.employee_id.work_email:
                    rec._send_ot_email('sg3d_overtime_approval_cost.email_template_ot_approved_to_employee')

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
            if rec.employee_id and rec.employee_id.work_email:
                cc = rec.hr_approver_id.email if stage == 'manager' and rec.hr_approver_id else None
                rec._send_ot_email(
                    'sg3d_overtime_approval_cost.email_template_ot_rejected_to_employee',
                    extra_email_to=cc,
                )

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

    def action_cancel_to_draft(self):
        """Cho phép người tạo hoặc quản lý rút phiếu chờ duyệt về nháp để sửa đổi."""
        for rec in self:
            if rec.state != 'to_approve':
                raise UserError(_("Chỉ có thể hủy gửi các yêu cầu đang Chờ duyệt Cấp 1."))
            if rec.create_uid != self.env.user and not self.env.is_admin() and self.env.user != rec.approver_id:
                raise UserError(_("Bạn không có quyền rút phiếu OT này về nháp."))
            rec.action_draft()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Đã rút về nháp'),
                'message': _('Yêu cầu OT đã được chuyển về trạng thái Mới tạo. Bạn có thể chỉnh sửa và gửi lại.'),
                'type': 'info',
                'sticky': False,
            }
        }

    def _compute_ot_amount(self):
        self.ensure_one()
        hourly_cost = self.hourly_cost_at_time or (self.employee_id.sudo().hourly_cost if 'hourly_cost' in self.employee_id._fields else 0.0)
        approved_h = self.approved_hours if self.approved_hours is not None and self.approved_hours > 0 else self.hours
        if self.line_ids and self.hours > 0:
            ratio = approved_h / self.hours
            return round(sum(self.line_ids.mapped('cost')) * ratio, 2)
        return round(approved_h * (self.factor or 1.0) * hourly_cost, 2)

    @api.model
    def action_recompute_all_ot_costs(self):
        """Hàm dùng cho Migration hoặc chạy thủ công để chuẩn hóa toàn bộ dữ liệu OT."""
        records = self.search([])
        count = 0
        for rec in records:
            if rec.date_start and rec.date_end:
                rec._sync_split_lines()
            if not rec.hourly_cost_at_time or rec.hourly_cost_at_time <= 0:
                if rec.employee_id:
                    rec.hourly_cost_at_time = rec.employee_id.sudo().hourly_cost if 'hourly_cost' in rec.employee_id._fields else 0.0
            if rec.state == 'approved':
                if not rec.approved_hours or rec.approved_hours <= 0:
                    rec.approved_hours = rec.hours
                rec._compute_overtime_cost()
                rec._generate_timesheet()
            count += 1
        _logger.info("SG3D OT: Đã đồng bộ và chuẩn hóa thành công %s phiếu OT.", count)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Hoàn tất'),
                'message': _('Đã chuẩn hóa và đồng bộ thành công %s phiếu OT trên toàn hệ thống!') % count,
                'type': 'success',
                'sticky': False,
            }
        }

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
            line_name = f'OT: {rec.name}' if rec.name and rec.name != _('New') else f'OT: #{rec.id}'
            total_ot_cost = rec._compute_ot_amount()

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
                    'unit_amount': rec.approved_hours,
                    'date': rec.date_start.date(),
                    'amount': -total_ot_cost,
                    'is_overtime': True,
                    'overtime_request_id': rec.id,
                    'ot_factor': rec.factor,
                    'ot_base_cost': (rec.hourly_cost_at_time or 0.0) * (rec.approved_hours or 0.0),
                    'ot_total_cost': total_ot_cost,
                })
                rec.timesheet_line_id = line.id
            else:
                existing.sudo().write({
                    'name': line_name,
                    'user_id': timesheet_user.id,
                    'unit_amount': rec.approved_hours,
                    'date': rec.date_start.date(),
                    'amount': -total_ot_cost,
                    'is_overtime': True,
                    'overtime_request_id': rec.id,
                    'ot_factor': rec.factor,
                    'ot_base_cost': (rec.hourly_cost_at_time or 0.0) * (rec.approved_hours or 0.0),
                    'ot_total_cost': total_ot_cost,
                })
                rec.timesheet_line_id = existing.id

    def read(self, fields=None, load='_classic_read'):
        """Ghi đè read để làm rỗng giá trị chi phí nếu không phải là OT Admin nhằm chặn xuất Excel an toàn."""
        res = super(OvertimeRequest, self).read(fields=fields, load=load)
        if fields and ('hourly_cost_at_time' in fields or 'overtime_cost' in fields) and not self.env.su:
            if not self.env.user.has_group('sg3d_overtime_approval_cost.group_sg3d_ot_admin'):
                for record in res:
                    if 'hourly_cost_at_time' in record:
                        record['hourly_cost_at_time'] = 0.0
                    if 'overtime_cost' in record:
                        record['overtime_cost'] = 0.0
        return res
