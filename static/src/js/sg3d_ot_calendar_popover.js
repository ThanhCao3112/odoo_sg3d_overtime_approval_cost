/** @odoo-module **/

import { Component } from "@odoo/owl";
import { formatDate } from "@web/core/l10n/dates";

export class Sg3dOtCalendarPopover extends Component {
    static template = "sg3d_overtime_approval_cost.CalendarGroupedPopover";
    static props = {
        close: Function,
        date: true,
        model: Object,
        records: Array,
    };

    get dialogTitle() {
        return formatDate(this.props.date, { format: "DDD" });
    }

    get recordGroups() {
        const groups = {};
        for (const record of this.props.records) {
            // Lấy tên dự án. Project ID được trả về dạng tuple [id, name] nếu có, 
            // nhưng trên rawRecord có thể không có nếu chưa add vào field.
            // Odoo calendar tự động lấy các trường trong <calendar> XML
            const projField = record.rawRecord.project_id;
            const projName = (Array.isArray(projField) && projField.length > 1) ? projField[1] : (projField || "Dự án khác");
            
            const empField = record.rawRecord.employee_id;
            const empName = (Array.isArray(empField) && empField.length > 1) ? empField[1] : "Chưa xác định";
            
            const taskField = record.rawRecord.task_id;
            const taskName = (Array.isArray(taskField) && taskField.length > 1) ? taskField[1] : "";
            
            const hours = record.rawRecord.hours || 0;
            
            if (!groups[projName]) {
                groups[projName] = {
                    title: projName,
                    items: [],
                };
            }
            
            groups[projName].items.push({
                id: record.id,
                empName: empName,
                taskName: taskName,
                hours: hours,
                colorIndex: record.colorIndex,
            });
        }
        
        return Object.values(groups);
    }
}
