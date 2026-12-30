from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.is_aca_tax_family_member import (
    claimed_in_other_tax_unit,
)
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_external_claimed_sum,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    one_time_energy_relief,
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
        linked = claimed_in_other_tax_unit(person, period)
        required = linked & person("medicaid_person_is_required_to_file", period)
        # The year's modified AGI includes Alaska's one-time energy relief,
        # which medicaid_magi_person leaves out.
        magi = person("medicaid_magi_person", period) + one_time_energy_relief(
            person, period, parameters
        )
        return claims * medicaid_external_claimed_sum(
            person, period, tax_unit("tax_unit_id", period), required * magi
        )
