from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


class hi_ccap_is_family_unit_member(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.HI
    label = "Member of the Hawaii CCAP family unit"
    documentation = (
        "Caretakers and children under 18. The family size counts these people, "
        "and from September 2021 only their income counts. The head and spouse "
        "of a tax unit stand in for the caretakers. An adult who files without a "
        "child may be the second parent or another relative. That adult stays, "
        "unless parent_1_id, parent_2_id or own_children_in_household name the "
        "parents, or the home already has two caretakers. In a home without anyone "
        "under 18, everyone counts. If the result is wrong for a home, enter a "
        "value for each person in it."
    )
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=24",
    )

    def formula(person, period, parameters):
        # HAR 17-798.3-2. A head or spouse stands in for a caretaker.
        p = parameters(period).gov.states.hi.bessd.ccap.age
        spm_unit = person.spm_unit
        child = person("age", period) < p.protective_child_limit
        filer = person("is_tax_unit_head_or_spouse", period) & ~child
        # A child's parent ids name a parent. Without ids, a filer with own
        # children in the home may be one.
        linked = (linked_child_count(person, period, child) > 0) | (
            filer & is_parent_of_child_in_spm_unit(person, period, child)
        )
        caretaker = linked | (filer & person.tax_unit.any(child))
        # A caretaker's spouse who files apart is a parent or stepparent.
        caretaker = caretaker | (filer & person.marital_unit.any(caretaker))
        # Any other filer may be the second parent, unless the entries name
        # the parents or the home already has two caretakers.
        settled = spm_unit.any(linked) | (spm_unit.sum(caretaker & ~child) >= 2)
        # A home without a child has no family unit to narrow.
        return child | caretaker | (filer & ~settled) | ~spm_unit.any(child)
