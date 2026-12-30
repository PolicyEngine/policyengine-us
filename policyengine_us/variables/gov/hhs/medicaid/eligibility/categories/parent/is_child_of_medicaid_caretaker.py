from policyengine_us.model_api import *


class is_child_of_medicaid_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Child in the care of a Medicaid parent or caretaker relative"
    documentation = (
        "Whether the person is a tax-unit dependent whose filer counts as "
        "their parent or other caretaker relative for Medicaid, before any "
        "age test. The parent and caretaker relative group (42 CFR 435.110) "
        "and the adult group's child coverage requirement (42 CFR "
        "435.119(c)) each apply their own age limit to this relationship."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.4",
        "https://www.ecfr.gov/current/title-42/section-435.110",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NJ/NJ-13-0011-MM1.pdf#page=31",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
        state = person.household("state_code_str", period)
        # Tax-unit filer roles proxy the caretaker relationship: 42 CFR
        # 435.4 names claiming the child as a tax dependent as an indicator
        # of primary responsibility for the child's care.
        is_dependent = person("is_tax_unit_dependent", period)
        # The tax relationship includes unrelated foster placements.
        # Test the Medicaid relationship separately unless the state
        # elects the option to count any responsible adult.
        in_foster_care = add(person, period, ["is_in_foster_care"]) > 0
        elects_any_adult = p.caretaker_relative.any_adult_option[state].astype(bool)
        kinship = person("medicaid_kinship_foster_child", period)
        return is_dependent & (~in_foster_care | elects_any_adult | kinship)
