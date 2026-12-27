from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._household_expected_children import (
    expected_children_from_other_members,
)


class medicaid_household_pregnancies(Variable):
    value_type = int
    entity = Person
    label = "Expected children in the Medicaid MAGI household size"
    documentation = (
        "The expected children counted in the person's MAGI household size. "
        "A pregnant woman counts every child she expects in her own household; "
        "another member counts up to the state's election under 42 CFR "
        "435.603(b) for each pregnant woman in their household."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(b)",
        # 1 Tex. Admin. Code 366.1107(h) as it read before November 20, 2016.
        "https://web.archive.org/web/20170906002357/https://www.sos.state.tx.us/texreg/archive/August52016/Proposed%20Rules/1.ADMINISTRATION.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.household
        state = person.household("state_code_str", period)
        expected = person("current_pregnancies", period)
        # What each pregnant member adds to the other members' households.
        counted = min_(expected, p.pregnant_member_expected_children_cap[state])
        from_other_members = expected_children_from_other_members(
            person, period, counted
        )
        tx = parameters(period).gov.states.tx.hhs.medicaid.household
        if not tx.other_adults_count_expected_children:
            # 1 Tex. Admin. Code 366.1107(h) then counted an unborn child only
            # for the pregnant woman and for a child in her household.
            # Candidate: us-tx:medicaid-pregnant-member-family-size-2014-2016
            # until registered.
            child = person("medicaid_non_filer_child_age_eligible", period)
            from_other_members = where((state == "TX") & ~child, 0, from_other_members)
        # Her own household counts every child she expects.
        return expected + from_other_members
