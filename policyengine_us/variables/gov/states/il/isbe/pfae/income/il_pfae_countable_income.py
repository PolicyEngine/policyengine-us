from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.isbe.eligibility.il_isbe_was_teen_parent_at_first_birth import (
    isbe_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


class il_pfae_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois PFAE countable income"
    unit = USD
    documentation = (
        "The income of the child's parents and guardians, with everybody's child "
        "support. An entry of il_pfae_parent_or_guardian_status goes first. It "
        "settles a guardian, an unrelated partner and a brother or sister "
        "without parent ids. Next, parent ids leave out a brother or sister of a "
        "preschool child who is nobody's parent. Then heads, spouses and parents "
        "count. A parent id or own_children_in_household settles a parent whom "
        "somebody claims as a dependent. If nobody is left, the whole unit's "
        "income counts."
    )
    definition_period = YEAR
    reference = "https://www.isbe.net/Documents/Preschool_for_All_Implementation_Manual.pdf#page=73"
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.isbe.income
        person = spm_unit.members
        # Tax roles alone can't tell an unrelated partner or an adult sibling
        # who files from a parent. Parent ids on both show a sibling, and an
        # entry of il_pfae_parent_or_guardian_status settles everybody else.
        status = person("il_pfae_parent_or_guardian_status", period)
        statuses = status.possible_values
        parent = isbe_parent(person, period)
        by_role = (
            person("is_tax_unit_head", period)
            | person("is_tax_unit_spouse", period)
            | parent
        ) & ~is_sibling_of_preschool_child(person, period, parent)
        parent_or_guardian = where(
            status == statuses.NOT_ENTERED,
            by_role,
            status == statuses.PARENT_OR_GUARDIAN,
        )
        # A total at a limit is inside it and a cent more is outside, so add
        # whole cents in 64 bits.
        income = np.zeros(person.count)
        for source in p.countable_sources:
            if source != "child_support_received":
                income = income + to_whole_cents(add(person, period, [source]))
        # The manual counts support even when recorded on a child.
        support = to_whole_cents(person("child_support_received", period))
        return where(
            spm_unit.any(parent_or_guardian),
            spm_unit.sum(where(parent_or_guardian, income, 0) + support),
            spm_unit("il_isbe_countable_income", period),
        )


def to_whole_cents(amount):
    """64-bit amounts, at the whole cent where the stored 32 bits stand for it."""
    stored = np.asarray(amount, dtype=np.float32)
    exact = stored.astype(np.float64)
    cents = np.round(exact, 2)
    return where(cents.astype(np.float32) == stored, cents, exact)


def is_sibling_of_preschool_child(person, period, is_parent):
    """Whether ids name a shared parent in the home, for nobody's parent."""
    first, second = co_resident_parent_indices(person, period)
    preschool = person("il_pfae_age_eligible_child", period)
    own_index = np.arange(person.count)
    sibling = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        shares_parent = np.zeros(person.count, dtype=bool)
        for parent in (first[member], second[member]):
            shares_parent |= (parent >= 0) & ((parent == first) | (parent == second))
        sibling |= (
            (member >= 0) & (member != own_index) & preschool[member] & shares_parent
        )
    return sibling & ~is_parent
