// Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

frappe.provide("erpnext.projects");

frappe.ui.form.on("Task", {
	setup: function (frm) {
		frm.make_methods = {
			Timesheet: () =>
				frappe.model.open_mapped_doc({
					method: "erpnext.projects.doctype.task.task.make_timesheet",
					frm: frm,
				}),
		};
	},

	onload: function (frm) {
		frm.set_query("task", "depends_on", function () {
			let filters = {
				name: ["!=", frm.doc.name],
			};
			if (frm.doc.project) filters["project"] = frm.doc.project;
			return {
				filters: filters,
			};
		});

		frm.set_query("parent_task", function () {
			let filters = {
				is_group: 1,
				name: ["!=", frm.doc.name],
			};
			if (frm.doc.project) filters["project"] = frm.doc.project;
			return {
				filters: filters,
			};
		});
	},

	is_group: function (frm) {
		frappe.call({
			method: "erpnext.projects.doctype.task.task.check_if_child_exists",
			args: {
				name: frm.doc.name,
			},
			callback: function (r) {
				if (r.message.length > 0) {
					let message = __(
						"Cannot convert Task to non-group because the following child Tasks exist: {0}.",
						[r.message.join(", ")]
					);
					frappe.msgprint(message);
					frm.reload_doc();
				}
			},
		});
	},

	validate: function (frm) {
		frm.doc.project && frappe.model.remove_from_locals("Project", frm.doc.project);
	},
});

frappe.ui.form.on("Task", {
	refresh: function (frm) {
		// 1. Make 'Completed On' Read Only
		frm.set_df_property("completed_on", "read_only", 1);

		// 2. Populate the Timeline Phase dropdown based on the Project Tracker
		set_timeline_phase_options(frm);
	},

	// --- LOGIC A: DATES & STATUS ---

	// When Project Stage is selected: Fetch Expected Days from Master
	custom_project_stage: function (frm) {
		if (frm.doc.custom_project_stage) {
			frappe.db.get_value(
				"Project Stage",
				frm.doc.custom_project_stage,
				"expected_days",
				function (r) {
					if (r && r.expected_days) {
						frm.set_value("custom_expected_days", r.expected_days);
					}
				}
			);
		}
	},

	// When Start Date changes: Recalculate End Date
	exp_start_date: function (frm) {
		calculate_end_date(frm);
	},

	// When Expected Days changes: Recalculate End Date
	custom_expected_days: function (frm) {
		calculate_end_date(frm);
	},

	// Auto-set 'Completed On' date when Status becomes Completed
	status: function (frm) {
		if (frm.doc.status === "Completed") {
			frm.set_value("completed_on", frappe.datetime.get_today());
		}
	},

	// --- LOGIC B: TIMELINE PHASE DROPDOWN ---

	// Update options if the user changes the Project field
	project: function (frm) {
		set_timeline_phase_options(frm);
	},
});

// ------------------------------------------------
// HELPER FUNCTIONS
// ------------------------------------------------

// 1. Calculate End Date Helper
function calculate_end_date(frm) {
	if (frm.doc.exp_start_date && frm.doc.custom_expected_days) {
		let new_end_date = frappe.datetime.add_days(
			frm.doc.exp_start_date,
			frm.doc.custom_expected_days
		);
		frm.set_value("exp_end_date", new_end_date);
	}
}

// 2. Timeline Phase Dropdown Helper
function set_timeline_phase_options(frm) {
	// Check if a project is selected
	if (!frm.doc.project) {
		frm.set_df_property("related_phase", "options", "");
		return;
	}

	// Find the Project Tracker linked to this Project
	frappe.call({
		method: "frappe.client.get_value",
		args: {
			doctype: "Project Tracker",
			filters: { project: frm.doc.project },
			fieldname: "name",
		},
		callback: function (r) {
			if (r.message && r.message.name) {
				let tracker_name = r.message.name;

				// Load the Project Tracker to access the child table
				frappe.call({
					method: "frappe.client.get",
					args: {
						doctype: "Project Tracker",
						name: tracker_name,
					},
					callback: function (res) {
						if (res.message && res.message.assembly_timelines) {
							// Extract the stages from the "Assembly Timelines" table
							let phases = res.message.assembly_timelines.map((d) => d.stage);

							// Remove empty values
							phases = phases.filter((p) => p);

							// Update the "Timeline Phase" dropdown options
							if (phases.length > 0) {
								frm.set_df_property("related_phase", "options", phases.join("\n"));
							} else {
								frm.set_df_property("related_phase", "options", "No Phases Found");
							}
						}
					},
				});
			} else {
				// If no Project Tracker exists for this project
				frm.set_df_property("related_phase", "options", "Project Tracker Not Found");
			}
		},
	});
}
