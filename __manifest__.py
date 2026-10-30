# -*- coding: utf-8 -*-
{
    'name': 'SG3D Overtime Approval & Cost',
    'version': '1.0.15',
    'summary': 'Quản lý yêu cầu làm thêm giờ, approval 2 cấp, bảng quy tắc hệ số OT linh động và tính chi phí OT',
    'description': """
        Module quản lý Overtime (OT):
        - Quản lý quá trình tăng ca của nhân viên.
        - Quy trình phê duyệt 2 cấp: Manager và HR.
        - Bảng cấu hình quy tắc hệ số OT linh động theo ngày/giờ (sg3d.overtime.factor.rule).
        - Phân tách rõ ràng số giờ theo từng hệ số (1.5, 2.0, 3.0) qua sg3d.overtime.request.line.
        - Popup xác nhận gửi duyệt chuyên nghiệp, hiển thị bảng quy định hệ số từng ngày.
        - Tự động nhận diện giờ hành chính sáng Thứ 7 và cảnh báo/ngăn chặn.
        - Ràng buộc bắt buộc cập nhật Kết quả công việc trước khi gửi duyệt.
        - Gắn OT với Project và Task, đồng bộ 2 chiều kết quả công việc.
        - Tính toán chi phí tăng ca dựa trên hourly_cost của hồ sơ nhân sự.
        - Tự động sinh nhật ký Timesheet (account.analytic.line) sau khi duyệt.
    """,
    'category': 'Human Resources',
    'author': 'Antigravity / SG3D',
    'license': 'LGPL-3',
    'depends': ['base', 'mail', 'hr', 'project', 'hr_timesheet'],
    'assets': {
        'web.assets_backend': [
            'sg3d_overtime_approval_cost/static/src/css/overtime_form.css',
            'sg3d_overtime_approval_cost/static/src/xml/sg3d_ot_calendar_popover.xml',
            'sg3d_overtime_approval_cost/static/src/js/sg3d_ot_calendar_popover.js',
            'sg3d_overtime_approval_cost/static/src/js/sg3d_ot_calendar_renderer.js',
            'sg3d_overtime_approval_cost/static/src/js/sg3d_ot_calendar_view.js',
        ],
    },
    'data': [
        'data/sequence.xml',
        'data/sync_default_groups.xml',
        'data/overtime_factor_rule_data.xml',
        'data/mail_template_ot.xml',
        'data/ir_cron.xml',
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/overtime_factor_rule_views.xml',
        'views/menu_views.xml',
        'views/overtime_request_views.xml',
        'views/overtime_submit_wizard_views.xml',
        'views/overtime_reject_wizard_views.xml',
        'views/overtime_approve_wizard_views.xml',
        'views/overtime_timesheet_report_views.xml',
        'views/project_task_views.xml',
        'views/timesheet_list_unblock.xml',
        'views/res_config_settings_views.xml',
        'views/hr_employee_views.xml',
    ],
    'installable': True,
    'application': True,
    'post_init_hook': 'post_init_hook',
}
