# -*- coding: utf-8 -*-
from odoo import api, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model
    def action_sync_sg3d_ot_groups(self):
        users = self.search([('share', '=', False)])
        users._sync_sg3d_ot_groups()
        return True

    def _sync_sg3d_ot_groups(self):
        """Đảm bảo mặc định:
        - Internal User -> OT User
        - Odoo Administrator -> OT Admin
        """
        if self.env.context.get('skip_sg3d_ot_group_sync'):
            return

        group_user = self.env.ref('base.group_user', raise_if_not_found=False)
        group_system = self.env.ref('base.group_system', raise_if_not_found=False)
        ot_user_group = self.env.ref('sg3d_overtime_approval_cost.group_sg3d_ot_user', raise_if_not_found=False)
        ot_admin_group = self.env.ref('sg3d_overtime_approval_cost.group_sg3d_ot_admin', raise_if_not_found=False)

        if not (group_user and group_system and ot_user_group and ot_admin_group):
            return

        for user in self:
            if user.share:
                continue

            groups_to_add = []
            if group_user in user.group_ids and ot_user_group not in user.group_ids:
                groups_to_add.append(ot_user_group.id)
            if group_system in user.group_ids and ot_admin_group not in user.group_ids:
                groups_to_add.append(ot_admin_group.id)

            if groups_to_add:
                user.sudo().with_context(skip_sg3d_ot_group_sync=True).write({
                    'group_ids': [(4, gid) for gid in groups_to_add]
                })

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        users._sync_sg3d_ot_groups()
        return users

    def write(self, vals):
        res = super().write(vals)
        trigger_fields = {'group_ids', 'share', 'active'}
        if trigger_fields.intersection(vals.keys()):
            self._sync_sg3d_ot_groups()
        return res
