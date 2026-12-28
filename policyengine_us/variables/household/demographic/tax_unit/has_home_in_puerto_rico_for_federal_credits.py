from policyengine_us.model_api import *


class has_home_in_puerto_rico_for_federal_credits(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Tax unit has a home in Puerto Rico for federal credits"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#c",
        "https://uscode.house.gov/us/usc/t26/s24/#k",
    )

    def formula(tax_unit, period, parameters):
        in_pr = tax_unit.household("state_code", period) == StateCode.PR
        person = tax_unit.members
        # Section 32(c)(4) treats extended active duty abroad as US residence.
        # Military status is the available proxy for extended active duty.
        military_filer = tax_unit.any(
            person("is_tax_unit_head_or_spouse", period) & person("is_military", period)
        )
        return in_pr & ~military_filer
