import frappe
from urllib.parse import urlencode

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.response["status_code"] = 403
		frappe.redirect(f"/login?{urlencode({'redirect-to': frappe.request.path})}")
		return context

	context.csrf_token = frappe.sessions.get_csrf_token()
	frappe.db.commit()  # nosempgrep
	context.full_width = 1
	context.no_breadcrumbs = 1
	context.no_header = 1
	context.title = "Asset Movement"
	context.current_user = frappe.session.user
	context.current_user_fullname = (
		frappe.db.get_value("User", frappe.session.user, "full_name") or frappe.session.user
	)
	return context
