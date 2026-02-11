// ********************************************************
// 1. CONFIGURATION
// ********************************************************
const CONST = {
    TOP_TABLE: 'stages',
    TOP_CHILD_DOCTYPE: 'Project Tracker Stage',
    BOTTOM_TABLE: 'assembly_timelines',
    FIELDS_TO_FETCH: ['project_name', 'customer']
};

frappe.ui.form.on('Project Tracker', {
    refresh: function(frm) {
        // Add Button
        frm.add_custom_button(__('Update Tasks'), () => {
            sync_tasks_from_project(frm);
        }).addClass('btn-primary');

        // Handle Dropdown updates safely
        update_phase_dropdowns(frm);
    },

    project: async function(frm) {
        if (!frm.doc.project) {
            ['project_name', 'customer', 'project_category', 'capacity', 'customer_group'].forEach(f => frm.set_value(f, ''));
            return;
        }

        try {
            // Fetch Project Details (safe for missing custom fields)
            let r = await frappe.call({
                method: 'frappe.client.get',
                args: {
                    doctype: 'Project',
                    name: frm.doc.project
                }
            });
            if (r.message) {
                let d = r.message;
                frm.set_value({
                    'project_name': d.project_name,
                    'customer': d.customer,
                    'project_category': d.custom_project_category || d.project_category || '',
                    'capacity': d.custom_capacity || d.capacity || ''
                });
            }

            // Fetch Customer Group (Chained)
            if (frm.doc.customer) {
                let c = await frappe.db.get_value('Customer', frm.doc.customer, 'customer_group');
                if (c.message) frm.set_value('customer_group', c.message.customer_group);
            }
        } catch (e) {
            console.error("Error fetching project details", e);
        }
    },

    // Trigger Template Fetch
    project_category: (frm) => fetch_timeline_template(frm),
    capacity: (frm) => fetch_timeline_template(frm)
});

// ********************************************************
// EVENTS: CHILD TABLES
// ********************************************************
frappe.ui.form.on(CONST.TOP_CHILD_DOCTYPE, {
    stages_add: (frm) => update_phase_dropdowns(frm),
    stages_remove: (frm) => calculate_totals(frm),
    actual_days: (frm) => calculate_totals(frm),
    related_phase: (frm) => calculate_totals(frm)
});

// ********************************************************
// LOGIC: FETCH TIMELINE TEMPLATE
// ********************************************************
async function fetch_timeline_template(frm) {
    if (!frm.doc.project_category || !frm.doc.capacity) return;

    try {
        if (!frappe.boot || !frappe.boot.doctypes || !frappe.boot.doctypes['Project Timeline Template']) {
            frm.clear_table(CONST.BOTTOM_TABLE);
            frm.refresh_field(CONST.BOTTOM_TABLE);
            frappe.msgprint(__('Project Timeline Template doctype is not installed.'));
            return;
        }

        // 1. Get Template Name
        let r = await frappe.db.get_value('Project Timeline Template', {
            'project_category': frm.doc.project_category,
            'capacity': frm.doc.capacity
        }, 'name');

        if (!r.message || !r.message.name) {
            frm.clear_table(CONST.BOTTOM_TABLE);
            frm.refresh_field(CONST.BOTTOM_TABLE);
            frappe.msgprint(`No Template found for: ${frm.doc.project_category} - ${frm.doc.capacity}`);
            return;
        }

        // 2. Get Template Details
        let template = await frappe.db.get_doc('Project Timeline Template', r.message.name);
        
        frm.clear_table(CONST.BOTTOM_TABLE);
        
        if (template.item && template.item.length) {
            template.item.forEach(row => {
                let child = frm.add_child(CONST.BOTTOM_TABLE);
                child.stage = row.stage;
                child.duration = row.duration;
                child.total_actual_days = 0;
                child.overdue_days = 0;
                child.status = "On Track";
            });
            
            frm.refresh_field(CONST.BOTTOM_TABLE);
            update_phase_dropdowns(frm); // Update dropdowns immediately
            
            frappe.show_alert({ message: "Timeline Loaded", indicator: "green" });
        }
    } catch (e) {
        frappe.msgprint(__("Error loading template. Check console."));
        console.error(e);
    }
}

// ********************************************************
// LOGIC: SYNC TASKS (High Performance)
// ********************************************************
async function sync_tasks_from_project(frm) {
    if (!frm.doc.project) {
        frappe.msgprint(__('Please select a Project first.'));
        return;
    }

    frappe.show_alert({ message: __('Fetching Tasks...'), indicator: 'orange' });

    try {
        const task_meta = frappe.get_meta('Task');
        const has_field = (fieldname) =>
            task_meta && task_meta.fields && task_meta.fields.some(f => f.fieldname === fieldname);
        let task_fields = ['name', 'exp_start_date', 'exp_end_date', 'completed_on', 'status', 'stage'];
        if (has_field('custom_project_stage')) task_fields.push('custom_project_stage');
        if (has_field('custom_timeline_phase')) task_fields.push('custom_timeline_phase');
        if (has_field('related_phase')) task_fields.push('related_phase');
        if (has_field('timeline_phase')) task_fields.push('timeline_phase');

        // 1. Fetch Tasks
        let tasks = await frappe.call({
            method: 'frappe.client.get_list',
            args: {
                doctype: 'Task',
                filters: { 'project': frm.doc.project, 'status': ['!=', 'Cancelled'] },
                fields: task_fields,
                limit_page_length: 500 // Increased limit
            }
        });

        tasks = tasks.message || [];
        if (tasks.length === 0) {
            frappe.msgprint(__('No tasks found.'));
            return;
        }

        // 2. Fetch Project Stages (Bulk)
        let stage_ids = [...new Set(tasks.map(t => t.custom_project_stage || t.stage).filter(Boolean))];
        let stages_map = {};

        if (stage_ids.length > 0) {
            let stages = await frappe.call({
                method: 'frappe.client.get_list',
                args: {
                    doctype: 'Project Stage',
                    filters: { 'name': ['in', stage_ids] },
                    fields: ['name', 'department', 'expected_days']
                }
            });
            
            // Create Hash Map for O(1) Lookup
            (stages.message || []).forEach(s => stages_map[s.name] = s);
        }

        // 3. Map existing rows for update checks
        let current_rows_map = {};
        (frm.doc[CONST.TOP_TABLE] || []).forEach(row => {
            current_rows_map[row.stage] = row;
        });

        // 4. Process Tasks (Direct Data Manipulation - No UI Refresh Loop)
        let update_count = 0;

        tasks.forEach((task) => {
            let stage_link = task.custom_project_stage || task.stage;
            if (!stage_link) return;

            let row = current_rows_map[stage_link];
            
            // If row doesn't exist, create it locally
            if (!row) {
                row = frm.add_child(CONST.TOP_TABLE);
                row.stage = stage_link;
                current_rows_map[stage_link] = row; // Add to map to prevent duplicates
            }

            let details = stages_map[stage_link] || {};

            // Update properties directly (Much faster than set_value)
            row.start_date = task.exp_start_date;
            row.end_date = task.exp_end_date;
            row.department = details.department;
            row.expected_days = details.expected_days;

            let timeline_phase = task.custom_timeline_phase || task.related_phase || task.timeline_phase;
            if (timeline_phase) {
                row.related_phase = timeline_phase;
            }

            // Calc Days
            if (task.completed_on && task.exp_start_date) {
                let diff = frappe.datetime.get_diff(task.completed_on, task.exp_start_date);
                row.actual_days = diff <= 0 ? 1 : diff;
            } else {
                row.actual_days = 0;
            }
            update_count++;
        });

        // 5. Single UI Refresh
        frm.refresh_field(CONST.TOP_TABLE);
        calculate_totals(frm);

        frappe.show_alert({ message: `Synced ${update_count} tasks`, indicator: 'green' });

    } catch (e) {
        frappe.msgprint(__("Error syncing tasks."));
        console.error(e);
    }
}

// ********************************************************
// LOGIC: UTILITIES
// ********************************************************
function update_phase_dropdowns(frm) {
    let phases = (frm.doc[CONST.BOTTOM_TABLE] || []).map(d => d.stage).filter(Boolean);
    
    // Only update if we have phases, otherwise keep default
    if (phases.length > 0) {
        frappe.meta.get_docfield(CONST.TOP_CHILD_DOCTYPE, "related_phase", frm.doc.name).options = phases.join('\n');
    }
}

function calculate_totals(frm) {
    let top_table = frm.doc[CONST.TOP_TABLE] || [];
    let bottom_table = frm.doc[CONST.BOTTOM_TABLE] || [];

    // Reset Totals Map
    let totals_map = {};

    // Sum up (Single Pass)
    top_table.forEach(task => {
        if (task.related_phase && task.actual_days) {
            totals_map[task.related_phase] = (totals_map[task.related_phase] || 0) + parseFloat(task.actual_days);
        }
    });

    // Update Bottom Table
    bottom_table.forEach(row => {
        let allowed = parseFloat(row.duration) || 0;
        let actual = totals_map[row.stage] || 0;

        row.total_actual_days = actual;

        if (actual > allowed) {
            row.overdue_days = actual - allowed;
            row.status = "Overdue";
        } else {
            row.overdue_days = 0;
            row.status = "On Track";
        }
    });

    frm.refresh_field(CONST.BOTTOM_TABLE);
}
