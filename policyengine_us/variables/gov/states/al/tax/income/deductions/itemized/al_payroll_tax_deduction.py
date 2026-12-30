from policyengine_us.model_api import *


class al_payroll_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Alabama itemized payroll tax deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.alabama.gov/wp-content/uploads/2026/01/25f40bk.pdf#page=19"
    )
    defined_for = StateCode.AL

    def formula(tax_unit, period, parameters):
        # Schedule A line 6 belongs to the filers. Self-employment tax
        # has its own abolition switch, independent of employee payroll tax.
        if parameters(period).gov.contrib.ubi_center.flat_tax.abolish_payroll_tax:
            return tax_unit_non_dep_add(tax_unit, period, ["self_employment_tax"])
        return tax_unit_non_dep_add(
            tax_unit,
            period,
            [
                "employee_social_security_tax",
                "employee_medicare_tax",
                "additional_medicare_tax",
                "employee_state_payroll_tax",
                "self_employment_tax",
            ],
        )
