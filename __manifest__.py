# -*- coding: utf-8 -*-
{
    'name': 'SG3D Overtime Approval & Cost',
    'version': '1.0.13',
    'summary': 'Quản lý yêu cầu làm thêm giờ, approval 2 cấp và tính chi phí OT',
    'description': """
        Module quản lý Overtime (OT):
        - Quản lý quá trình tăng ca của nhân viên.
        - Quy trình phê duyệt 2 cấp: Manager và HR.
        - Gắn OT với Project và Task.
        - Tính toán chi phí tăng ca dựa trên hourly_cost của hồ sơ nhân sự.
        - Tự động sinh nhật ký Timesheet (account.analytic.line) sau khi duyệt.
    """,
    'category': 'Human Resources',
    'author': 'Antigravity / SG3D',
    'license': 'LGPL-3',
    'depends': ['base', 'mail', 'hr', 'project', 'hr_timesheet'],
    'assets': {
        'web.assets_web': [
            'sg3d_overtime_approval_cost/static/src/css/fontawesome_fix.css',
            'sg3d_overtime_approval_cost/static/src/css/overtime_form.css',
        ],
    },
    'data': [
        'data/sequence.xml',
        'data/sync_default_groups.xml',
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/overtime_request_views.xml',
        'views/overtime_reject_wizard_views.xml',
        'views/overtime_timesheet_report_views.xml',
        'views/project_task_views.xml',
        'views/timesheet_list_unblock.xml',
        'views/menu_views.xml',
    ],
    'installable': True,
    'application': True,
    'post_init_hook': 'post_init_hook',
}
