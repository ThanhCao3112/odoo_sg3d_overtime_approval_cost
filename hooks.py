# -*- coding: utf-8 -*-
from odoo import api, SUPERUSER_ID


def post_init_hook(env):
    """Sau khi cài module: đồng bộ quyền OT mặc định cho user hiện có."""
    users = env['res.users'].search([('share', '=', False)])
    users._sync_sg3d_ot_groups()
