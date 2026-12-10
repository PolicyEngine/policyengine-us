from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class chip_income_level(Variable):
    value_type = float
    entity = Person
    label = "CHIP-related income level"
    unit = "/1"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/42/457.315"

    def formula(person, period, parameters):
        # 42 CFR 457.315(a) gives CHIP the Medicaid MAGI household income, so
        # the two levels differ only through the poverty guideline for each
        # program's household size.
        state_group = person.household("state_group_str", period)
        medicaid_guideline = fpg(
            person("medicaid_household_size", period), state_group, period, parameters
        )
        chip_guideline = fpg(
            person("chip_household_size", period), state_group, period, parameters
        )
        return person("medicaid_income_level", period) * (
            medicaid_guideline / chip_guideline
        )
