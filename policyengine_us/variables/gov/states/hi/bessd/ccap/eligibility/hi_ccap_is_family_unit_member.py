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
        "and from September 2021 only their income counts. Name both parents "
        "in parent_1_id and parent_2_id if both live with the child. Adults, "
        "including dependents, can also report own_children_in_household. "
        "If no parent information is entered for a single filer's child, "
        "another adult filing alone stays in the family as a possible second "
        "parent. Everyone counts in homes without minors. To override the "
        "result, enter a value for each person in the home."
    )
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=24",
    )

    def formula(person, period, parameters):
        # HAR 17-798.3-2. A head or spouse stands in for a caretaker.
        p = parameters(period).gov.states.hi.bessd.ccap.age
        spm_unit = person.spm_unit
        age = person("age", period)
        child = age < p.protective_child_limit
        filer = person("is_tax_unit_head_or_spouse", period) & ~child
        # A child's parent ids name a parent. Without ids, a filer with own
        # children in the home may be one.
        linked = (linked_child_count(person, period, child) > 0) | (
            filer & is_parent_of_child_in_spm_unit(person, period, child)
        )
        # The website fills blank parent slots with zero. A child naming
        # this adult already makes them linked above, so only an unlinked
        # adult needs a child with a free slot in the same SPM unit.
        open_slot = (person("parent_1_id", period) == 0) | (
            person("parent_2_id", period) == 0
        )
        reports_more = person("own_children_in_household", period) > linked_child_count(
            person, period
        )
        # Assume nobody is less than 12 years older than their own child.
        # A grandparent could be reporting a grown child. This bound only
        # limits the extra inference and never removes an existing parent.
        youngest_adult = person.household.min(where(child, np.inf, age))
        linked = linked | (
            ~child
            & reports_more
            & spm_unit.any(child & open_slot)
            & (age < youngest_adult + 12)
        )
        caretaker = linked | (filer & person.tax_unit.any(child))
        # A caretaker's spouse who files apart is a parent or stepparent.
        caretaker = caretaker | (filer & person.marital_unit.any(caretaker))
        # Any other filer may be the second parent, unless the entries name
        # the parents or the home already has two caretakers.
        settled = spm_unit.any(linked) | (spm_unit.sum(caretaker & ~child) >= 2)
        # A home without a child has no family unit to narrow.
        return child | caretaker | (filer & ~settled) | ~spm_unit.any(child)
