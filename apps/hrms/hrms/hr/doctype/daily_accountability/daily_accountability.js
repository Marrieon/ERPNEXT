frappe.ui.form.on("Daily Accountability", {
	setup(frm) {
		const make_query = () => ({
			filters: {
				department: frm.doc.department || "",
				is_active: 1,
			},
		});

		["goal_focus", "progress_cards"].forEach((fieldname) => {
			frm.set_query("goal", fieldname, make_query);
		});
	},
});
