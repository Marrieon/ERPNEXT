from frappe.model.document import Document


class ProjectTrackerStage(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        department: DF.Link | None
        expected_days: DF.Int
        parent: DF.Data
        parentfield: DF.Data
        parenttype: DF.Data
        phase: DF.Data | None
        stage: DF.Link
    # end: auto-generated types
    pass
