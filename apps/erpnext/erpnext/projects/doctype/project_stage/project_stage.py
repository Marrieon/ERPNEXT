from frappe.model.document import Document


class ProjectStage(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        department: DF.Link | None
        expected_days: DF.Float
        phase: DF.Literal["", "Workshop", "Site"]
        stage_name: DF.Data
    # end: auto-generated types
    pass
