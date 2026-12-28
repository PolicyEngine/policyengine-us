from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_external_claimed_sum,
)


class aca_magi_of_dependents_in_other_tax_units(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Signed MAGI of required filers claimed from other tax units for the premium tax credit"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-1#p-1.36B-1(e)(1)"

    # The test of who has to file starts with the 2015 parameters.
    def formula_2015(tax_unit, period, parameters):
        claims = tax_unit("aca_dependents_in_other_tax_units", period) > 0
        if not claims.any():
            return tax_unit.empty_array()
        person = tax_unit.members
        required = person("medicaid_person_is_required_to_file", period)
        return claims * medicaid_external_claimed_sum(
            person,
            period,
            tax_unit("tax_unit_id", period),
            required * person("medicaid_magi_person", period),
        )
