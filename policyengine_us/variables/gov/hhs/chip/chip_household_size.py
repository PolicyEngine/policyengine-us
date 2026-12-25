from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._household_expected_children import (
    expected_children_from_other_members,
)


class chip_household_size(Variable):
    value_type = int
    entity = Person
    label = "CHIP MAGI household size"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-457.315",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(b)",
    )

    def formula(person, period, parameters):
        # 42 CFR 457.315(a) gives CHIP the Medicaid MAGI household, and a state
        # with a separate CHIP makes the 435.603(b) election again on plan
        # page CS15. Only the expected children of a pregnant member can
        # differ between the two household sizes.
        p = parameters(period).gov.hhs.chip.household
        state = person.household("state_code_str", period)
        expected = person("current_pregnancies", period)
        # What each pregnant member adds to the other members' households.
        counted = min_(expected, p.pregnant_member_expected_children_cap[state])
        # Her own household counts every child she expects.
        expected_children = expected + expected_children_from_other_members(
            person, period, counted
        )
        members = person("medicaid_household_size", period) - person(
            "medicaid_household_pregnancies", period
        )
        return members + expected_children
