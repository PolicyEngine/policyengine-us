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
        # Schedule A line 6 deducts the self-employment tax paid during the
        # year for earlier years. Without that entry this year's tax stands in.
        paid = tax_unit("al_self_employment_tax_paid_for_earlier_years", period)
        this_year = tax_unit_non_dep_add(tax_unit, period, ["self_employment_tax"])
        self_employment_tax = where(paid >= 0, paid, this_year)
        # Self-employment tax has its own abolition switch, independent of
        # employee payroll tax.
        if parameters(period).gov.contrib.ubi_center.flat_tax.abolish_payroll_tax:
            return self_employment_tax
        return self_employment_tax + tax_unit_non_dep_add(
            tax_unit,
            period,
            [
                "employee_social_security_tax",
                "employee_medicare_tax",
                "additional_medicare_tax",
                "employee_state_payroll_tax",
            ],
        )
