from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    unlinked_parent,
)


class wv_works_has_specified_relative(Variable):
    value_type = bool
    entity = Person
    label = "Lives with a West Virginia WORKS specified relative"
    definition_period = MONTH
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=335"
    defined_for = StateCode.WV
    documentation = (
        "True when a linked parent lives in the household. Otherwise the model "
        "presumes that an older adult in the SPM unit is a specified relative, "
        "such as a grandparent, even when a linked parent lives elsewhere. The "
        "other linked parent of the person's own child is not presumed one. "
        "A child without parent links can also live with an older minor whom "
        "the inputs identify as a parent. Supply this flag when the caretaker "
        "is unrelated or the relationship is known."
    )

    def formula(person, period, parameters):
        year = period.this_year
        parent_1, parent_2 = co_resident_parent_indices(person, year)
        has_parent = (parent_1 >= 0) | (parent_2 >= 0)
        age = person("age", year)
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        # Two people whom a child's links name are partners, not relatives.
        both = (parent_1 >= 0) & (parent_2 >= 0)
        first, second = parent_1[both], parent_2[both]
        partners = np.concatenate(
            (first * person.count + second, second * person.count + first)
        )
        own_row = np.arange(person.count)
        older_adult = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(person.spm_unit):
            is_partner = np.isin(own_row * person.count + member, partners)
            older_adult |= (
                (member >= 0)
                & (age[member] >= adult_age)
                & (age[member] > age)
                & ~is_partner
            )
        # Without links, an is_parent input or an own-child count can still
        # show that a minor in the unit is the child's parent.
        is_unlinked_parent = unlinked_parent(person, year)
        oldest_parent = person.spm_unit.max(where(is_unlinked_parent, age, -1))
        older_parent = (
            (oldest_parent > age) & ~is_unlinked_parent & ~has_parent_ids(person, year)
        )
        return has_parent | older_adult | older_parent
