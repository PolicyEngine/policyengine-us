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
        "Whether a relative with an eligible immigration status lives in this "
        "person's family. Maine TANF reads it for pupils of 19 to 21. On one tax "
        "return, is_related_to_head_or_spouse decides. For a pupil with a separate "
        "return, enter own_children_in_household for the parent or parent_1_id for "
        "the pupil. If the pupil claims a parent or grandparent, enter "
        "is_parent_of_filer_or_spouse or is_grandparent_of_filer_or_spouse for them."
    )
    definition_period = YEAR
    # Rule 118A, chapter II, E(1): a child lives with a specified relative.
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=83"
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        age = person("age", period)
        eligible_status = person("is_citizen_or_legal_immigrant", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        related = person("is_related_to_head_or_spouse", period)
        elder = person("is_parent_or_grandparent_of_filer_or_spouse", period)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        parent_1, parent_2 = co_resident_parent_indices(person, period)
        without_ids = ~has_parent_ids(person, period)
        # own_children_in_household doesn't say whose parent somebody is. It shows
        # the pupil's parent only if it covers everybody at home who is young enough.
        young_enough = np.zeros(person.count)
        for member in household_member_indices(person):
            young_enough += (
                (member >= 0)
                & without_ids[member]
                & (age - age[member] >= PARENT_AGE_GAP)
            )
        children = person("own_children_in_household", period)
        unnamed_children = max_(children - linked_child_count(person, period), 1)
        known_parent = possible_parent(person, period) & (
            young_enough <= unnamed_children
        )
        # NOTE: Somebody else that much older may be the parent of a pregnant pupil,
        # or a partner. The entries can't tell, so the pupil counts as a child.
        is_pregnant = person("is_pregnant", period)
        has_relative = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(person.spm_unit):
            same_return = tax_unit[member] == tax_unit
            claims_pupil = same_return & filer[member] & ~filer
            claimed_elder = same_return & filer & elder[member]
            named = (member == parent_1) | (member == parent_2)
            old_enough = age[member] - age >= PARENT_AGE_GAP
            presumed = (
                without_ids
                & related
                & old_enough
                & (known_parent[member] | is_pregnant)
            )
            has_relative |= (
                (member >= 0)
                & eligible_status[member]
                & where(claims_pupil, related, claimed_elder | named | presumed)
            )
        return has_relative
