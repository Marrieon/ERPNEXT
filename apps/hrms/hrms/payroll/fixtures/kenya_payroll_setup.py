import frappe
from frappe.utils import nowdate


TAXABLE = "(gross_pay - NSSF - SHIF - AHL)"
DISPLAY_TAXABLE = (
    "(base - "
    "((base if base <= 72000 else 72000) * 0.06) - "
    "((base * 0.0275) if (base * 0.0275) >= 300 else 300) - "
    "(base * 0.015))"
)
TAX_EXPR = (
    f"({TAXABLE} * 0.10) if {TAXABLE} <= 24000 else "
    f"(2400 + ({TAXABLE} - 24000) * 0.25) if {TAXABLE} <= 32333 else "
    f"(4483 + ({TAXABLE} - 32333) * 0.30) if {TAXABLE} <= 500000 else "
    f"(144783 + ({TAXABLE} - 500000) * 0.325) if {TAXABLE} <= 800000 else "
    f"(242283 + ({TAXABLE} - 800000) * 0.35)"
)
DISPLAY_TAX_EXPR = (
    f"({DISPLAY_TAXABLE} * 0.10) if {DISPLAY_TAXABLE} <= 24000 else "
    f"(2400 + ({DISPLAY_TAXABLE} - 24000) * 0.25) if {DISPLAY_TAXABLE} <= 32333 else "
    f"(4483 + ({DISPLAY_TAXABLE} - 32333) * 0.30) if {DISPLAY_TAXABLE} <= 500000 else "
    f"(144783 + ({DISPLAY_TAXABLE} - 500000) * 0.325) if {DISPLAY_TAXABLE} <= 800000 else "
    f"(242283 + ({DISPLAY_TAXABLE} - 800000) * 0.35)"
)
PAYE_FORMULA = f"(({TAX_EXPR}) - 2400) if ({TAX_EXPR}) > 2400 else 0"
INCOME_TAX_FORMULA = TAX_EXPR
DISPLAY_INCOME_TAX_FORMULA = DISPLAY_TAX_EXPR


COMPONENTS = [
    {
        "salary_component": "Basic Salary",
        "salary_component_abbr": "BS",
        "type": "Earning",
        "is_tax_applicable": 1,
    },
    {
        "salary_component": "Taxable Income",
        "salary_component_abbr": "TAXABLE",
        "type": "Earning",
        "statistical_component": 0,
        "do_not_include_in_total": 1,
        "remove_if_zero_valued": 0,
        "amount_based_on_formula": 1,
        "formula": DISPLAY_TAXABLE,
    },
    {
        "salary_component": "NSSF",
        "salary_component_abbr": "NSSF",
        "type": "Deduction",
        "depends_on_payment_days": 0,
        "amount_based_on_formula": 1,
        "formula": "(gross_pay if gross_pay <= 72000 else 72000) * 0.06",
    },
    {
        "salary_component": "SHIF",
        "salary_component_abbr": "SHIF",
        "type": "Deduction",
        "depends_on_payment_days": 0,
        "amount_based_on_formula": 1,
        "formula": "(gross_pay * 0.0275) if (gross_pay * 0.0275) >= 300 else 300",
    },
    {
        "salary_component": "Housing Levy",
        "salary_component_abbr": "AHL",
        "type": "Deduction",
        "depends_on_payment_days": 0,
        "amount_based_on_formula": 1,
        "formula": "gross_pay * 0.015",
    },
    {
        "salary_component": "PAYE",
        "salary_component_abbr": "PAYE",
        "type": "Deduction",
        "depends_on_payment_days": 0,
        "amount_based_on_formula": 1,
        "is_income_tax_component": 1,
        "formula": PAYE_FORMULA,
    },
    {
        "salary_component": "Income Tax",
        "salary_component_abbr": "INCTAX",
        "type": "Deduction",
        "statistical_component": 0,
        "do_not_include_in_total": 1,
        "remove_if_zero_valued": 0,
        "depends_on_payment_days": 0,
        "amount_based_on_formula": 1,
        "formula": DISPLAY_INCOME_TAX_FORMULA,
    },
]


STRUCTURE_NAME = "Kenya Standard Payroll"


def setup(company=None, assignments=None):
    """Create salary components and a salary structure for Kenya payroll."""
    company = _resolve_company(company)
    currency = frappe.get_cached_value("Company", company, "default_currency")

    _ensure_salary_components()
    _ensure_salary_structure(company, currency)

    if assignments:
        _create_assignments(company, assignments)

    return {
        "company": company,
        "salary_structure": STRUCTURE_NAME,
        "assignments": len(assignments or []),
    }


def _resolve_company(company):
    if company:
        return company

    default_company = frappe.defaults.get_user_default("Company")
    if default_company:
        return default_company

    companies = frappe.get_all("Company", pluck="name")
    if len(companies) == 1:
        return companies[0]

    frappe.throw("Please pass a company name to setup().")


def _ensure_salary_components():
    for data in COMPONENTS:
        name = data["salary_component"]
        if frappe.db.exists("Salary Component", name):
            doc = frappe.get_doc("Salary Component", name)
            doc.update(data)
        else:
            doc = frappe.get_doc({"doctype": "Salary Component", **data})
        doc.save(ignore_permissions=True)


def _ensure_salary_structure(company, currency):
    doc = None
    if frappe.db.exists("Salary Structure", STRUCTURE_NAME):
        try:
            doc = frappe.get_doc("Salary Structure", STRUCTURE_NAME)
            if doc.docstatus == 1:
                return
        except frappe.DoesNotExistError:
            doc = None

    if not doc:
        doc = frappe.get_doc(
            {
                "doctype": "Salary Structure",
                "name": STRUCTURE_NAME,
                "company": company,
                "currency": currency,
                "is_active": "Yes",
                "payroll_frequency": "Monthly",
            }
        )

    doc.company = company
    doc.currency = currency
    doc.is_active = "Yes"
    doc.payroll_frequency = "Monthly"

    component_map = {row["salary_component"]: row for row in COMPONENTS}

    doc.set("earnings", [])
    doc.append(
        "earnings",
        {
            "salary_component": "Basic Salary",
            "amount_based_on_formula": 1,
            "formula": "base * 1",
        },
    )
    doc.append(
        "earnings",
        {
            "salary_component": "Taxable Income",
            "amount_based_on_formula": 1,
            "formula": TAXABLE,
        },
    )

    doc.set("deductions", [])
    for component_name in ["NSSF", "SHIF", "Housing Levy", "Income Tax", "PAYE"]:
        component = component_map.get(component_name, {})
        doc.append(
            "deductions",
            {
                "salary_component": component_name,
                "amount_based_on_formula": component.get("amount_based_on_formula", 0),
                "formula": component.get("formula", ""),
            },
        )

    try:
        doc.save(ignore_permissions=True)
    except frappe.DoesNotExistError:
        doc.insert(ignore_permissions=True, ignore_if_duplicate=True)
    if doc.docstatus == 0:
        doc.submit()


def _create_assignments(company, assignments):
    for item in assignments:
        if not item.get("employee"):
            continue
        if frappe.db.exists(
            "Salary Structure Assignment",
            {"employee": item["employee"], "salary_structure": STRUCTURE_NAME},
        ):
            continue

        assignment = frappe.get_doc(
            {
                "doctype": "Salary Structure Assignment",
                "employee": item["employee"],
                "salary_structure": STRUCTURE_NAME,
                "from_date": item.get("from_date") or nowdate(),
                "base": item.get("base") or 0,
                "company": company,
            }
        )
        assignment.save(ignore_permissions=True)
        assignment.submit()


def create_salary_slip_for_assignment(assignment_name, start_date, end_date, posting_date=None):
    ssa = frappe.db.get_value(
        "Salary Structure Assignment",
        {"name": assignment_name},
        ["employee", "company", "salary_structure", "docstatus"],
        as_dict=True,
    )
    if not ssa or ssa.docstatus != 1:
        frappe.throw("Salary Structure Assignment must be submitted.")

    salary_structure = frappe.get_doc("Salary Structure", ssa.salary_structure)

    slip = frappe.new_doc("Salary Slip")
    slip.employee = ssa.employee
    slip.company = ssa.company
    slip.salary_structure = ssa.salary_structure
    slip.start_date = start_date
    slip.end_date = end_date
    slip.posting_date = posting_date or end_date
    slip.payroll_frequency = salary_structure.payroll_frequency
    slip.process_salary_structure()
    slip.insert(ignore_permissions=True)
    return slip.name


def ensure_holiday_list_for_company(company, holiday_list_name, from_date, to_date):
    if not frappe.db.exists("Holiday List", holiday_list_name):
        holiday_list = frappe.get_doc(
            {
                "doctype": "Holiday List",
                "holiday_list_name": holiday_list_name,
                "from_date": from_date,
                "to_date": to_date,
            }
        )
        holiday_list.insert(ignore_permissions=True)
    frappe.db.set_value("Company", company, "default_holiday_list", holiday_list_name)
    return holiday_list_name


def recompute_salary_slip(slip_name):
    slip = frappe.get_doc("Salary Slip", slip_name)
    if slip.docstatus != 0:
        frappe.throw("Salary Slip must be in draft to recompute.")
    slip.process_salary_structure()
    slip.save(ignore_permissions=True)
    return slip.name




def apply_formulas_to_salary_structure(structure_name=STRUCTURE_NAME):
    component_map = {row["salary_component"]: row for row in COMPONENTS}
    rows = frappe.get_all(
        "Salary Detail",
        filters={"parent": structure_name},
        fields=["name", "parentfield", "salary_component"],
    )

    for row in rows:
        if row.parentfield == "earnings":
            if row.salary_component == "Basic Salary":
                frappe.db.set_value(
                    "Salary Detail",
                    row.name,
                    {"amount_based_on_formula": 1, "formula": "base * 1"},
                )
            elif row.salary_component == "Taxable Income":
                frappe.db.set_value(
                    "Salary Detail",
                    row.name,
                    {
                        "amount_based_on_formula": 1,
                        "formula": DISPLAY_TAXABLE,
                        "statistical_component": 0,
                        "do_not_include_in_total": 1,
                    },
                )
        elif row.parentfield == "deductions":
            component = component_map.get(row.salary_component, {})
            frappe.db.set_value(
                "Salary Detail",
                row.name,
                {
                    "amount_based_on_formula": component.get("amount_based_on_formula", 0),
                    "formula": component.get("formula", ""),
                    "statistical_component": component.get("statistical_component", 0),
                    "do_not_include_in_total": component.get("do_not_include_in_total", 0),
                },
            )

    frappe.db.delete(
        "Salary Detail",
        {"parent": structure_name, "parentfield": "earnings", "salary_component": "House Allowance"},
    )

    return structure_name


def ensure_tax_display_rows(structure_name=STRUCTURE_NAME):
    """Ensure Taxable Income (earning) and Income Tax (deduction) rows exist."""
    existing = frappe.get_all(
        "Salary Detail",
        filters={"parent": structure_name},
        fields=["name", "parentfield", "salary_component"],
    )
    existing_map = {(row.parentfield, row.salary_component) for row in existing}

    if ("earnings", "Taxable Income") not in existing_map:
        row = frappe.get_doc(
            {
                "doctype": "Salary Detail",
                "parent": structure_name,
                "parenttype": "Salary Structure",
                "parentfield": "earnings",
                "salary_component": "Taxable Income",
                "amount_based_on_formula": 1,
                "formula": DISPLAY_TAXABLE,
                "statistical_component": 0,
                "do_not_include_in_total": 1,
            }
        )
        row.insert(ignore_permissions=True)

    if ("deductions", "Income Tax") not in existing_map:
        row = frappe.get_doc(
            {
                "doctype": "Salary Detail",
                "parent": structure_name,
                "parenttype": "Salary Structure",
                "parentfield": "deductions",
                "salary_component": "Income Tax",
                "amount_based_on_formula": 1,
                "formula": DISPLAY_INCOME_TAX_FORMULA,
                "statistical_component": 0,
                "do_not_include_in_total": 1,
            }
        )
        row.insert(ignore_permissions=True)

    return structure_name


def remove_salary_slip_components(slip_name, components):
    if not components:
        return slip_name
    frappe.db.delete(
        "Salary Detail",
        {"parent": slip_name, "salary_component": ["in", components]},
    )
    return slip_name


def debug_salary_slip_data(slip_name):
    slip = frappe.get_doc("Salary Slip", slip_name)
    data, _default = slip.get_data_for_eval()
    return {
        "employee": slip.employee,
        "company": slip.company,
        "salary_structure": slip.salary_structure,
        "start_date": slip.start_date,
        "end_date": slip.end_date,
        "base": data.get("base"),
        "gross_pay": slip.gross_pay,
        "earnings_count": len(slip.get("earnings") or []),
        "deductions_count": len(slip.get("deductions") or []),
    }


def create_salary_structure_assignment(employee, company, from_date, base, salary_structure=STRUCTURE_NAME):
    assignment = frappe.get_doc(
        {
            "doctype": "Salary Structure Assignment",
            "employee": employee,
            "salary_structure": salary_structure,
            "from_date": from_date,
            "base": base,
            "company": company,
        }
    )
    assignment.insert(ignore_permissions=True)
    assignment.submit()
    return assignment.name
