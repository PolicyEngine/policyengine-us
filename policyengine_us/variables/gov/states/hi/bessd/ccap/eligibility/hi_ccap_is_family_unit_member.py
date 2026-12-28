from policyengine_us.model_api import *


class hi_ccap_is_family_unit_member(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.HI
    label = "Member of the Hawaii CCAP family unit"
    documentation = (
        "Caretakers and children under 18. The family size counts these people, "
        "and from September 2021 only their income counts. The head and spouse "
        "of a tax unit stand in for the caretakers. In a home without anyone under "
        "18, everyone counts. If the result is wrong for a home, enter a value "
        "for each person in it."
    )
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=24",
    )

    def formula(person, period, parameters):
        # HAR 17-798.3-2. Use the activity test's head/spouse proxy for
        # caretakers. A home without a child has no family unit to narrow.
        p = parameters(period).gov.states.hi.bessd.ccap.age
        child = person("age", period) < p.protective_child_limit
        caretaker = person("is_tax_unit_head_or_spouse", period)
        return child | caretaker | ~person.spm_unit.any(child)
