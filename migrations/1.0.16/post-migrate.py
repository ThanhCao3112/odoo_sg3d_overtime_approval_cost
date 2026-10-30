# -*- coding: utf-8 -*-
import logging
from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

def migrate(cr, version):
    """
    Migration script to version 1.0.16:
    Chuẩn hóa toàn bộ dữ liệu OT:
    - Đồng bộ lại bảng chi tiết khung giờ line_ids theo date_start và date_end.
    - Tính lại hours, factor, hourly_cost_at_time, overtime_cost.
    - Cập nhật số tiền trên Timesheet (account.analytic.line) cho các phiếu đã duyệt.
    """
    if not version:
        return

    _logger.info("SG3D OT Migration 1.0.16: Bắt đầu chuẩn hóa dữ liệu OT...")
    env = api.Environment(cr, SUPERUSER_ID, {})
    
    try:
        env['sg3d.overtime.request'].action_recompute_all_ot_costs()
        _logger.info("SG3D OT Migration 1.0.16: Hoàn tất chuẩn hóa toàn bộ phiếu OT thành công!")
    except Exception as e:
        _logger.error("SG3D OT Migration 1.0.16: Gặp lỗi khi chạy chuẩn hóa: %s", e)

