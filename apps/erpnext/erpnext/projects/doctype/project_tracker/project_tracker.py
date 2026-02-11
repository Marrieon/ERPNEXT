from frappe.model.document import Document

class ProjectTracker(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from erpnext.projects.doctype.project_tracker_stage.project_tracker_stage import ProjectTrackerStage
        from frappe.types import DF

        capacity: DF.Link
        project: DF.Link
        project_category: DF.Link
        stages: DF.Table[ProjectTrackerStage]
    # end: auto-generated types
    pass
