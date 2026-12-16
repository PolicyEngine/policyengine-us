from policyengine_us.model_api import *


class medicaid_household_income_member(Variable):
    value_type = float
    entity = Person
    label = "Countable person income for Medicaid MAGI household income"
    unit = USD
    documentation = (
        "The person's MAGI-based income (medicaid_magi_person) as counted in "
        "another member's non-filer household, or zero for a child excluded "
        "under 42 CFR 435.603(d)(2)(i). It can be negative; "
        "medicaid_household_income floors the household's total."
    )
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)"

    def formula(person, period, parameters):
        # Florida ESS 2230.0403 keeps the earnings of a student outside
        # a parent’s household even when no tax return is required.
        in_florida = person.household("state_code", period) == StateCode.FL
        excluded = (
            person("medicaid_non_filer_child_age_eligible", period)
            & ~person("medicaid_person_is_required_to_file", period)
            & (~in_florida | person("medicaid_in_parent_household", period))
        )

        return where(excluded, 0, person("medicaid_magi_person", period))
