from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    possible_parent,
)

# Someone less than this many years older is not taken for a person's parent.
# Not parameterized because this is an imputation rather than a policy rule.
PARENT_AGE_GAP = 12


class me_tanf_pupil_lives_with_relative(Variable):
    value_type = bool
    entity = Person
    label = "Maine TANF pupil lives with a relative"
    documentation = (
        "Whether a specified relative lives with this pupil, regardless of "
        "whether the relative can receive assistance. On one tax "
        "return, is_related_to_head_or_spouse decides. For a pupil with a separate "
        "return, enter own_children_in_household for the parent or parent_1_id for "
        "the pupil. If the pupil claims a parent or grandparent, enter "
        "is_parent_of_filer_or_spouse or is_grandparent_of_filer_or_spouse for them."
    )
    definition_period = YEAR
    # Rule 118A, chapter II, E(1)–(2) and 22 M.R.S. § 3762(3)(B)(4).
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=83"
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        has_relative = np.zeros(person.count, dtype=bool)
        for _, relative, _, _ in pupil_links(person, period):
            has_relative |= relative
        return has_relative


def pupil_links(person, period):
    """Yield the member, relative link, earlier eligibility proxy and spouse link."""
    age = person("age", period)
    eligible_status = person("is_citizen_or_legal_immigrant", period)
    filer = person("is_tax_unit_head_or_spouse", period)
    related = person("is_related_to_head_or_spouse", period)
    elder = person("is_parent_or_grandparent_of_filer_or_spouse", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    couple = person.marital_unit.reference_entity.members_entity_id
    parent_1, parent_2 = co_resident_parent_indices(person, period)
    without_ids = ~has_parent_ids(person, period)
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    open_slot = (first == 0) | (second == 0)
    rows = np.arange(person.count)
    home = person.household.reference_entity.members_entity_id
    possible_children = np.zeros(person.count)
    # own_children_in_household doesn't say whose parent somebody is. It shows
    # the pupil's parent only if it covers everybody at home who is young enough.
    young_enough = np.zeros(person.count)
    for member in household_member_indices(person):
        possible_children += (
            (member >= 0)
            & open_slot[member]
            & (parent_1[member] != rows)
            & (parent_2[member] != rows)
            & (age - age[member] >= PARENT_AGE_GAP)
        )
        young_enough += (
            (member >= 0) & without_ids[member] & (age - age[member] >= PARENT_AGE_GAP)
        )
    children = person("own_children_in_household", period)
    remaining = children - linked_child_count(person, period)
    covers_all = (remaining > 0) & (remaining >= possible_children)
    unnamed_children = max_(remaining, 1)
    known_parent = possible_parent(person, period) & (young_enough <= unnamed_children)
    # Pregnancy alone cannot establish a link to an ineligible adult.
    is_pregnant = person("is_pregnant", period)
    # A couple that the model paired by age alone may be a parent and a child.
    guessed = person.marital_unit("is_couple_inferred_from_ages", period)
    for member in group_member_indices(person.spm_unit):
        other = (member >= 0) & (member != rows) & (home[member] == home)
        same_return = tax_unit[member] == tax_unit
        spouse = (couple == couple[member]) | (same_return & filer & filer[member])
        claims_pupil = same_return & filer[member] & ~filer
        claimed_elder = same_return & filer & elder[member]
        named = (member == parent_1) | (member == parent_2)
        old_enough = age[member] - age >= PARENT_AGE_GAP
        presumed = (
            without_ids
            & related
            & old_enough
            & (guessed | (couple != couple[member]))
            & (known_parent[member] | is_pregnant)
        )
        previous = (
            other
            & eligible_status[member]
            & where(claims_pupil, related, claimed_elder | named | presumed)
        )
        sibling = (
            (first != 0) & ((first == first[member]) | (first == second[member]))
        ) | ((second != 0) & ((second == first[member]) | (second == second[member])))
        # An absent parent leaves one slot. Only a count covering every
        # possible child can fill it, never pregnancy or age alone.
        counted = open_slot & related & old_enough & covers_all[member]
        # Preserve the no-ID parent flag and pregnancy proxies. A positive
        # count, however, must also cover children with one open slot.
        inferred = (
            presumed
            & ~spouse
            & (
                (known_parent[member] & (children[member] == 0))
                | (is_pregnant & eligible_status[member])
            )
        )
        relative = other & (
            named
            | sibling
            | counted
            | where(claims_pupil, related, claimed_elder | inferred)
        )
        yield member, relative, previous, spouse
