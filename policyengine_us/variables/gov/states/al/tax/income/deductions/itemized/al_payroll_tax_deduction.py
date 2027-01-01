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
        # Schedule A line 6 belongs to the filers, while employee_payroll_tax
        # is the whole return's, entered or calculated. Take out what the
        # dependents pay themselves.
        person = tax_unit.members
        fica = person("employee_social_security_tax", period) + person(
            "employee_medicare_tax", period
        )
        dependents = tax_unit.sum(fica * person("is_tax_unit_dependent", period))
        employee = max_(tax_unit("employee_payroll_tax", period) - dependents, 0)
        return employee + tax_unit_non_dep_add(
            tax_unit, period, ["self_employment_tax"]
        )
