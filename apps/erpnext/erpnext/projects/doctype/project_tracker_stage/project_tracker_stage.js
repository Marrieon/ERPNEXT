frappe.ui.form.on('Project Tracker Stage', {
    stage: function(frm, cdt, cdn) {
        set_stage_dates(cdt, cdn);
    },
    expected_days: function(frm, cdt, cdn) {
        set_stage_dates(cdt, cdn);
    },
    start_date: function(frm, cdt, cdn) {
        set_stage_dates(cdt, cdn);
    }
});

function set_stage_dates(cdt, cdn) {
    const row = locals[cdt][cdn];
    if (!row || !row.start_date || row.expected_days == null) {
        return;
    }

    const expected_days = flt(row.expected_days);
    const end_date = frappe.datetime.add_days(row.start_date, expected_days);
    frappe.model.set_value(cdt, cdn, 'end_date', end_date);

    const actual_days = frappe.datetime.get_day_diff(end_date, row.start_date);
    frappe.model.set_value(cdt, cdn, 'actual_days', actual_days);
}
