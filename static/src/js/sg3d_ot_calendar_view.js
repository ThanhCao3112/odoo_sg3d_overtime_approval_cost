/** @odoo-module **/

import { calendarView } from "@web/views/calendar/calendar_view";
import { registry } from "@web/core/registry";
import { Sg3dOtCalendarRenderer } from "./sg3d_ot_calendar_renderer";

export const sg3dOtCalendarView = {
    ...calendarView,
    Renderer: Sg3dOtCalendarRenderer,
};

registry.category("views").add("sg3d_ot_calendar", sg3dOtCalendarView);
