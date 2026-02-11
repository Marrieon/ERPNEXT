frappe.ui.form.on('Project Stage', {
    expected_days: function(frm) {
        set_stage_dates(frm);
    },
    start_date: function(frm) {
        set_stage_dates(frm);
    }
});

function set_stage_dates(frm) {
    if (!frm.doc.start_date || frm.doc.expected_days == null) {
        return;
    }

    const expected_days = flt(frm.doc.expected_days);
    const end_date = frappe.datetime.add_days(frm.doc.start_date, expected_days);
    frm.set_value('end_date', end_date);

    const actual_days = frappe.datetime.get_day_diff(end_date, frm.doc.start_date);
    frm.set_value('actual_days', actual_days);
}
