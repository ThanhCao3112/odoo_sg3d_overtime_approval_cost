/** @odoo-module **/

import { CalendarRenderer } from "@web/views/calendar/calendar_renderer";
import { CalendarCommonRenderer } from "@web/views/calendar/calendar_common/calendar_common_renderer";
import { CalendarYearRenderer } from "@web/views/calendar/calendar_year/calendar_year_renderer";
import { Sg3dOtCalendarPopover } from "./sg3d_ot_calendar_popover";
import { usePopover } from "@web/core/popover/popover_hook";

export class Sg3dOtCalendarCommonRenderer extends CalendarCommonRenderer {
    setup() {
        super.setup();
        this.customPopover = usePopover();
    }

    onEventLimitClick(info) {
        this.fc.api.unselect();
        const date = info.date;
        const records = info.segs.map(seg => this.props.model.records[seg.event.id]).filter(Boolean);
        
        this.customPopover.open(info.dayEl, {
            date: date,
            records: records,
            model: this.props.model,
            close: () => this.customPopover.close(),
        }, {
            popoverClass: "o_cw_popover sg3d_ot_grouped_popover",
        });
        
        return false;
    }
}

export class Sg3dOtCalendarYearRenderer extends CalendarYearRenderer {
    static components = {
        ...CalendarYearRenderer.components,
        Popover: Sg3dOtCalendarPopover,
    };
}

export class Sg3dOtCalendarRenderer extends CalendarRenderer {
    static components = {
        ...CalendarRenderer.components,
        month: Sg3dOtCalendarCommonRenderer,
        week: Sg3dOtCalendarCommonRenderer,
        day: Sg3dOtCalendarCommonRenderer,
        year: Sg3dOtCalendarYearRenderer,
    };
}
