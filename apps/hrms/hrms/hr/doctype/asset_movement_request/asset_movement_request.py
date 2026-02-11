# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime


class AssetMovementRequest(Document):
	def validate(self):
		self._set_requested_by()
		self._set_signed_on()
		self._validate_signature_owner()
		self._validate_supervisor_signoff()
		self._validate_serial_no()

	def _set_requested_by(self):
		if not self.requested_by:
			self.requested_by = frappe.session.user

	def _set_signed_on(self):
		if self.supervisor_signature:
			if not self.supervisor_signed_on:
				self.supervisor_signed_on = now_datetime()
		else:
			self.supervisor_signed_on = None

	def _validate_signature_owner(self):
		if self.supervisor_signature:
			if not self.supervisor:
				self.supervisor = frappe.session.user
			elif self.supervisor != frappe.session.user:
				frappe.throw(_("Only the selected supervisor can sign this request."))

	def _validate_supervisor_signoff(self):
		if self.status == "Sent for Repair":
			if not self.supervisor:
				frappe.throw(_("Supervisor is required before sending for repair."))
			if not self.supervisor_signature:
				frappe.throw(_("Supervisor signature is required before sending for repair."))

	def _validate_serial_no(self):
		if not self.serial_no:
			frappe.throw(_("Serial Number is required."))


@frappe.whitelist()
def get_movement_metrics():
	if not frappe.has_permission("Asset Movement Request", "read"):
		frappe.throw(_("Not permitted."), frappe.PermissionError)

	return {
		"total": frappe.db.count("Asset Movement Request"),
		"pending": frappe.db.count("Asset Movement Request", {"status": "Pending Supervisor"}),
		"approved": frappe.db.count("Asset Movement Request", {"status": "Approved"}),
		"sent_for_repair": frappe.db.count("Asset Movement Request", {"status": "Sent for Repair"}),
		"returned": frappe.db.count("Asset Movement Request", {"status": "Returned"}),
	}


@frappe.whitelist()
def create_movement_request(data):
	if frappe.session.user == "Guest":
		frappe.throw(_("Login required."), frappe.PermissionError)

	payload = frappe.parse_json(data) if isinstance(data, str) else data or {}
	payload = frappe._dict(payload)

	doc = frappe.new_doc("Asset Movement Request")
	doc.request_date = payload.get("request_date") or frappe.utils.today()
	doc.status = payload.get("status") or "Pending Supervisor"
	doc.purpose = payload.get("purpose")
	doc.asset = payload.get("asset")
	doc.serial_no = payload.get("serial_no")
	doc.asset_name = payload.get("asset_name")
	doc.destination = payload.get("destination")
	doc.expected_return_date = payload.get("expected_return_date")
	doc.notes = payload.get("notes")
	doc.supervisor = payload.get("supervisor")
	doc.supervisor_signature = payload.get("supervisor_signature")

	doc.insert()

	return {"name": doc.name}
