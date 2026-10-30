# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from datetime import date, datetime, time
from dateutil.relativedelta import relativedelta
from pytz import timezone

class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    hourly_cost = fields.Monetary(
        string='Chi phí theo giờ',
        compute='_compute_hourly_cost',
        store=True,
        readonly=True,
        compute_sudo=True,
        help="Tự động tính dựa trên Lương hợp đồng và chu kỳ ngày công chuẩn (26-25)."
    )

    def _get_standard_working_days(self, target_date=None):
        """
        Tính số ngày làm việc chuẩn trong chu kỳ (ví dụ 26 đến 25)
        dựa trên lịch làm việc của nhân viên.
        """
        self.ensure_one()
        if not target_date:
            target_date = date.today()
        
        # Lấy cấu hình ngày bắt đầu chu kỳ (mặc định 26)
        cycle_day_str = self.env['ir.config_parameter'].sudo().get_param('sg3d_ot.payroll_cycle_day', '26')
        try:
            cycle_day = int(cycle_day_str)
        except:
            cycle_day = 26
            
        if target_date.day >= cycle_day:
            date_from = target_date.replace(day=cycle_day)
            date_to = (target_date + relativedelta(months=1)).replace(day=cycle_day - 1)
        else:
            date_from = (target_date - relativedelta(months=1)).replace(day=cycle_day)
            date_to = target_date.replace(day=cycle_day - 1)
            
        # Đếm số ngày làm việc trong lịch Odoo
        if not self.resource_calendar_id:
            return 22.0 # Mặc định nếu không có lịch
            
        # Đảm bảo dải thời gian bao phủ trọn vẹn từ 00:00:00 ngày bắt đầu đến 23:59:59 ngày kết thúc
        # Sử dụng timezone của lịch để tính chính xác
        tz = timezone(self.resource_calendar_id.tz or 'UTC')
        dt_from = tz.localize(datetime.combine(date_from, time.min))
        dt_to = tz.localize(datetime.combine(date_to, time.max))
        
        work_data = self.resource_calendar_id.get_work_duration_data(
            dt_from,
            dt_to,
            compute_leaves=False
        )
        return work_data.get('days', 22.0)

    @api.depends('version_id', 'version_id.wage', 'resource_calendar_id')
    def _compute_hourly_cost(self):
        for emp in self:
            # Lấy lương cơ bản từ phiên bản hợp đồng đang hiệu lực (Odoo 19 / Open HRMS uses version_id)
            contract = emp.sudo().version_id
            if not contract:
                # Nếu không có phiên bản được chọn, thử lấy phiên bản đang hiệu lực (Active)
                contract = self.env['hr.version'].sudo().search([
                    ('employee_id', '=', emp.id),
                    ('active', '=', True)
                ], limit=1, order='contract_date_start desc')
            
            wage = contract.wage if contract else 0.0
            
            # Tính ngày công chuẩn cho chu kỳ hiện tại
            standard_days = emp._get_standard_working_days(date.today())
            
            if standard_days > 0:
                # Công thức: Lương / (Ngày công chuẩn * 8 giờ)
                # Làm tròn thành số nguyên theo yêu cầu 12-2
                emp.hourly_cost = round(wage / (standard_days * 8))
            else:
                emp.hourly_cost = 0.0

    def action_update_hourly_cost(self):
        """Hàm thủ công để cập nhật lại toàn bộ chi phí theo giờ (Dùng cho Cron job)"""
        employees = self.search([])
        for emp in employees:
            emp._compute_hourly_cost()

class HrVersion(models.Model):
    _inherit = 'hr.version'

    def write(self, vals):
        res = super(HrVersion, self).write(vals)
        if 'wage' in vals or 'active' in vals:
            for contract in self:
                if contract.employee_id:
                    contract.employee_id._compute_hourly_cost()
        return res
