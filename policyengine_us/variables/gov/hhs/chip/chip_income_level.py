from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class chip_income_level(Variable):
    value_type = float
    entity = Person
    label = "CHIP-related income level"
    unit = "/1"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-457.315"

    def formula(person, period, parameters):
        # 42 CFR 457.315(a) gives CHIP the Medicaid MAGI household income, so
        # the two levels differ only through the poverty guideline for each
        # program's household size.
        # Where the sizes differ, the income is divided by the CHIP guideline
        # directly, as medicaid_income_level divides it by the Medicaid one.
        # Rescaling medicaid_income_level instead would round the stored 32-bit
        # level twice, and income exactly at a limit could then fail the test.
        # A supplied medicaid_income_level therefore carries to CHIP only where
        # the two sizes match; where they differ, the level comes from
        # medicaid_household_income.
        chip_size = person("chip_household_size", period)
        state_group = person.household("state_group_str", period)
        chip_guideline = fpg(chip_size, state_group, period, parameters)
        return where(
            chip_size == person("medicaid_household_size", period),
            person("medicaid_income_level", period),
            person("medicaid_household_income", period) / chip_guideline,
        )
