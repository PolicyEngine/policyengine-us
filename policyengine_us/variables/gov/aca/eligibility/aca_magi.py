from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi import (
    magi_household_income,
    magi_return_tax_unit,
)


class aca_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA-related modified AGI for this tax unit"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",
        "https://www.ecfr.gov/current/title-26/section-1.36B-1#p-1.36B-1(e)(1)",
    )
    documentation = (
        "Household income for the premium tax credit: the return's MAGI, "
        "including both spouses' additions on a joint return, plus the MAGI "
        "of other tax family members who are required to file. The total is "
        "floored at zero after selecting those members."
    )

    def formula(tax_unit, period, parameters):
        tax_unit = magi_return_tax_unit(tax_unit, period)
        person = tax_unit.members
        filers = person("is_aca_filer", period)
        family = person("is_aca_tax_family_member", period)
        dependent = person("is_tax_unit_dependent", period)
        needs_aca_sum = tax_unit.any((~filers & ~family) | (filers != ~dependent))
        medicaid_magi = tax_unit("medicaid_magi", period)
        if not needs_aca_sum.any():
            return medicaid_magi

        required_to_file = person("medicaid_person_is_required_to_file", period)
        income = magi_household_income(
            tax_unit, period, parameters, ~filers & family & required_to_file, filers
        )
        return where(needs_aca_sum, max_(0, income), medicaid_magi)
