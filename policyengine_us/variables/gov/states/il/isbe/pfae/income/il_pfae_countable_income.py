from policyengine_us.model_api import *
from policyengine_us.tools.marital_units import couples_by_household
from policyengine_us.variables.gov.states.il.isbe.eligibility.il_isbe_was_teen_parent_at_first_birth import (
    isbe_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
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
        "without parent IDs. If a grandparent is the child's court-appointed "
        "guardian, enter PARENT_OR_GUARDIAN. Parent IDs exclude a grandparent "
        "or sibling of every preschool child in the unit. Their husband "
        "or wife is excluded too. If a child names fewer than two parents, "
        "that person can be the other one and still counts if married to a "
        "sibling, if less than 12 years older than the child's parent, or if "
        "own_children_in_household can only mean that child. For a sibling who "
        "is nobody's parent, one preschool child with a shared parent is "
        "enough. Then heads, spouses and parents "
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
        # Parent IDs can identify grandparents and siblings across preschool
        # children but cannot show guardianship. An explicit status comes first.
        status = person("il_pfae_parent_or_guardian_status", period)
        statuses = status.possible_values
        parent = isbe_parent(person, period)
        by_role = (
            person("is_tax_unit_head", period)
            | person("is_tax_unit_spouse", period)
            | parent
        ) & ~is_relative_not_parent(
            person,
            period,
            parent,
            parent & (status != statuses.NEITHER),
            status == statuses.PARENT_OR_GUARDIAN,
        )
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


def is_relative_not_parent(person, period, is_parent, counted, guardian):
    """Whether ids show a relative of the preschool children, not a parent.

    A brother or sister names a parent whom the child names too. Whoever is
    nobody's parent is left out if one preschool child shows this.
    A grandparent is named by a parent whom the child names and whose
    income counts. A grandparent, and a brother or sister with a child of
    their own, are left out only if every preschool child in the unit
    shows it. Whom a child names stays.
    Their husband or wife is left out too, unless a preschool child has room
    for another parent and that person can be the one.
    """
    first, second = co_resident_parent_indices(person, period)
    preschool = person("il_pfae_age_eligible_child", period)
    units = person.spm_unit.reference_entity.members_entity_id
    own_index = np.arange(person.count)
    sibling = np.zeros(person.count, dtype=bool)
    children = np.zeros(person.count, dtype=int)
    shown = np.zeros(person.count, dtype=int)
    age = person("age", period)
    named_by_child = np.zeros(person.count, dtype=bool)
    oldest_parent = np.full(person.count, -np.inf)
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    names_two = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    settled = np.zeros(person.count, dtype=int)
    is_grandparent = np.zeros(person.count, dtype=bool)
    other_child = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        child = (member >= 0) & (member != own_index) & preschool[member]
        named = np.zeros(person.count, dtype=bool)
        shares_parent = np.zeros(person.count, dtype=bool)
        grandparent = np.zeros(person.count, dtype=bool)
        for parent in (first[member], second[member]):
            known = parent >= 0
            oldest_parent = np.maximum(
                oldest_parent, where(child & known, age[parent], -np.inf)
            )
            named |= known & (parent == own_index)
            shares_parent |= known & ((parent == first) | (parent == second))
            grandparent |= (
                known
                & counted[parent]
                & (units[parent] == units)
                & ((first[parent] == own_index) | (second[parent] == own_index))
            )
        named_by_child |= child & named
        settled += child & names_two[member]
        is_grandparent |= child & grandparent
        # A child who names this person is already in linked_child_count.
        other_child |= (
            (member >= 0)
            & ~named
            & ~(preschool | names_two)[member]
            & (age >= age[member] + PARENT_AGE_GAP)
        )
        sibling |= child & shares_parent
        children += child
        shown += child & ~named & (shares_parent | grandparent)
    every_child = (shown > 0) & (shown == children)
    filer = person("is_tax_unit_head", period) | person("is_tax_unit_spouse", period)
    spouse = spouse_rows(person)
    at_home = (spouse >= 0) & (units[spouse] == units)

    def married_to(relative):
        on_return = filer & person.tax_unit.any(filer & relative)
        return on_return | (at_home & relative[spouse])

    # Without entered roles the return can take the child's other parent for the
    # spouse of a relative. A child count that no other person at home can
    # explain shows this, and so do an age close to the known parent's and a
    # sibling who seems to be the spouse.
    relative = every_child & ~guardian
    unexplained = person("own_children_in_household", period) > linked_child_count(
        person, period
    )
    may_be_parent = (settled < children) & (
        ~married_to(relative & is_grandparent)
        | (age < oldest_parent + PARENT_AGE_GAP)
        | (unexplained & ~other_child)
    )
    relatives_spouse = married_to(relative) & ~named_by_child & ~may_be_parent
    return (sibling & ~is_parent) | every_child | relatives_spouse


def spouse_rows(person):
    """The row of each person's husband or wife, or -1.

    Another home's entries can change the couple that the model finds without
    marital units, so each home is looked at by itself.
    """
    row = np.arange(person.count)
    couples = couples_by_household(person.simulation)
    if couples is None:
        marital = person.marital_unit
        other = marital.sum(row) - row
        return where(marital.nb_persons() == 2, other, -1).astype(int)
    # A chart repeats the people in the same order.
    size = len(couples[0])
    other = np.tile(couples[0], person.count // size)
    return where(other >= 0, other + row // size * size, -1)
