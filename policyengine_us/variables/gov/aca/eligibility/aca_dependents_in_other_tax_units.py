from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.is_aca_tax_family_member import (
    aca_filer_claims,
    claimed_in_other_tax_unit,
)
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_external_claimed_sum,
)


class aca_dependents_in_other_tax_units(Variable):
    value_type = int
    entity = TaxUnit
    label = "Premium tax credit dependents listed in other tax units"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-1#p-1.36B-1(d)"

    # The test of who has to file starts with the 2015 parameters. Before 2015
    # nobody's income can be added, so the family size leaves these people out too.
    def formula_2015(tax_unit, period, parameters):
        person = tax_unit.members
        linked = claimed_in_other_tax_unit(person, period)
        if not linked.any():
            return tax_unit.empty_array()
        _, can_claim = aca_filer_claims(person, period)
        return can_claim * medicaid_external_claimed_sum(
            person, period, tax_unit("tax_unit_id", period), linked
        )
