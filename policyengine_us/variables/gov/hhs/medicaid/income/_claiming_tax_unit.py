from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


NO_MEDICAID_CLAIMING_TAX_UNIT_ID = 0


def _sum_by_positive_id(target_id, member_id, values):
    target_id = np.asarray(target_id).astype(int)
    member_id = np.asarray(member_id).astype(int)
    values = np.asarray(values, dtype=float)
    result = np.zeros_like(target_id, dtype=float)
    valid_members = member_id > NO_MEDICAID_CLAIMING_TAX_UNIT_ID

    if not np.any(valid_members):
        return result

    unique_ids, inverse = np.unique(member_id[valid_members], return_inverse=True)
    sums = np.bincount(
        inverse,
        weights=values[valid_members],
        minlength=len(unique_ids),
    )
    index = np.searchsorted(unique_ids, target_id)
    safe_index = np.clip(index, 0, len(unique_ids) - 1)
    matched = (target_id > NO_MEDICAID_CLAIMING_TAX_UNIT_ID) & (
        unique_ids[safe_index] == target_id
    )
    return where(matched, sums[safe_index], result)


def _value_by_positive_id(target_id, member_id, values, selector):
    target_id = np.asarray(target_id).astype(int)
    member_id = np.asarray(member_id).astype(int)
    values = np.asarray(values, dtype=float)
    selector = np.asarray(selector).astype(bool)
    result = np.zeros_like(target_id, dtype=float)
    valid_members = (member_id > NO_MEDICAID_CLAIMING_TAX_UNIT_ID) & selector

    if not np.any(valid_members):
        return result

    valid_member_id = member_id[valid_members]
    valid_values = values[valid_members]
    unique_ids, index = np.unique(valid_member_id, return_index=True)
    selected_values = valid_values[index]
    lookup_index = np.searchsorted(unique_ids, target_id)
    safe_index = np.clip(lookup_index, 0, len(unique_ids) - 1)
    matched = (target_id > NO_MEDICAID_CLAIMING_TAX_UNIT_ID) & (
        unique_ids[safe_index] == target_id
    )
    return where(matched, selected_values[safe_index], result)


def nonresident_parent_claim(person, period):
    """Under (f)(2)(iii), one parent at home and the other claiming away."""
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    possible = (first != 0) & (second != 0) & (first != second)
    if not np.any(possible):
        return possible

    home_first, home_second = co_resident_parent_indices(person, period)
    possible &= (home_first >= 0) ^ (home_second >= 0)
    if not np.any(possible):
        return possible

    # A cross-home link requires unique person ids. A duplicate must
    # never make the choice of parent depend on row order.
    ids, rows, counts = np.unique(
        person("person_id", period), return_index=True, return_counts=True
    )
    unique = ids[counts == 1]
    possible &= np.isin(first, unique) & np.isin(second, unique)
    away = np.where(home_first >= 0, second, first)
    parent = rows[np.searchsorted(ids, away).clip(max=len(ids) - 1)]
    home = person.household.reference_entity.members_entity_id
    unit = person.tax_unit.reference_entity.members_entity_id
    known = person("medicaid_has_known_claiming_tax_unit", period)
    claim = person("medicaid_claiming_tax_unit_id", period)
    unit_id = person.tax_unit("tax_unit_id", period)
    unit_ids, frequency = np.unique(
        unit_id[person.tax_unit.reference_entity.members_position == 0],
        return_counts=True,
    )
    claims = np.where(
        known,
        (unit_id[parent] == claim) & np.isin(claim, unit_ids[frequency == 1]),
        unit[parent] == unit,
    )
    resident = np.maximum(home_first, home_second)
    filer = person("is_tax_unit_head_or_spouse", period)
    # A joint claim by both named parents does not identify one claimant.
    return (
        possible
        & person("medicaid_non_filer_child_age_eligible", period)
        & (home[parent] != home)
        & filer[parent]
        & ~(filer[resident] & (unit[resident] == unit[parent]))
        & claims
    )


def medicaid_in_current_tax_household(person, period):
    """Count the filer's own dependents and retain spouses (42 CFR 435.603(f))."""
    known = person("medicaid_has_known_claiming_tax_unit", period)
    exception = person("medicaid_tax_dependent_exception_non_custodial_parent", period)
    if np.any(exception & ~known):
        # Without a resolved nonresident filer, keep the outside-claim fallback.
        exception = exception & ~nonresident_parent_claim(person, period)
    claimed_elsewhere = person("is_tax_unit_dependent", period) & where(
        known,
        person("medicaid_claiming_tax_unit_id", period)
        != person.tax_unit("tax_unit_id", period),
        person("claimed_as_dependent_on_another_return", period) | exception,
    )
    if not np.any(claimed_elsewhere):
        return ~claimed_elsewhere

    # (f)(4) restores only the filer's own resident spouse here.
    from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
        medicaid_parent_indices,
    )
    from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
        _spouse_rule,
    )

    unit = person.tax_unit.reference_entity.members_entity_id
    home = person.household.reference_entity.members_entity_id
    filer = person("is_tax_unit_head_or_spouse", period)
    is_spouse = _spouse_rule(person, period, *medicaid_parent_indices(person, period))
    # A default marital unit can pair a filer with a minor child.
    adults = person.marital_unit.all(person("age", period) >= 18)
    for member in group_member_indices(person.marital_unit):
        claimed_elsewhere &= ~(
            (member >= 0)
            & adults
            & filer[member]
            & (unit[member] == unit)
            & (home[member] == home)
            & is_spouse(member)
        )
    return ~claimed_elsewhere


def medicaid_external_claimed_sum(person, period, target_tax_unit_id, values):
    current_tax_unit_id = person.tax_unit("tax_unit_id", period)
    claiming_tax_unit_id = person("medicaid_claiming_tax_unit_id", period)
    external_claim = person("medicaid_has_known_claiming_tax_unit", period) & (
        claiming_tax_unit_id != current_tax_unit_id
    )

    return _sum_by_positive_id(
        target_tax_unit_id,
        claiming_tax_unit_id,
        values * external_claim,
    )


def medicaid_claiming_tax_unit_value(person, period, values):
    claiming_tax_unit_id = person("medicaid_claiming_tax_unit_id", period)
    current_tax_unit_id = person.tax_unit("tax_unit_id", period)
    tax_unit_head = person("is_tax_unit_head", period)
    return _value_by_positive_id(
        claiming_tax_unit_id,
        current_tax_unit_id,
        values,
        tax_unit_head,
    )


def medicaid_known_claim_by_named_parent(person, period):
    """Resolve parent ids against a known claiming tax unit elsewhere.

    Returns two person arrays: whether a known claiming tax unit other than
    the person's own claims them, and whether that unit's head or spouse is a
    parent the person's ids name. An id matches the head's or spouse's
    person_id wherever they live, unless it names a co-resident, in which
    case that co-resident must be the head or spouse. Both are false for
    everyone when no parent id is set.

    Matching a claimant elsewhere by person_id relies on the id contract in
    _parent_links: with a known claiming tax unit, person ids must be
    distinct across the simulation. When they collide, the co-resident
    preference is a fallback, not a recovered identity.
    """
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    none = np.zeros(person.count, dtype=bool)
    if not np.any((parent_1 != 0) | (parent_2 != 0)):
        return none, none

    tax_unit_id = person.tax_unit("tax_unit_id", period)
    claiming_tax_unit_id = person("medicaid_claiming_tax_unit_id", period)
    claimed_elsewhere = person("medicaid_has_known_claiming_tax_unit", period) & (
        claiming_tax_unit_id != tax_unit_id
    )
    person_id = person("person_id", period)
    home_first, home_second = co_resident_parent_indices(person, period)
    # A repeated second id is the first parent again.
    slots = [
        (parent_1, home_first),
        (np.where(parent_2 == parent_1, 0, parent_2), home_second),
    ]
    named = none
    for role in ["is_tax_unit_head", "is_tax_unit_spouse"]:
        in_role = person(role, period)
        # 0 when the claiming unit has nobody in the role; ids are nonzero.
        claimant_id = _value_by_positive_id(
            claiming_tax_unit_id, tax_unit_id, person_id, in_role
        )
        for parent_id, home in slots:
            home_is_claimant = in_role[home] & (
                tax_unit_id[home] == claiming_tax_unit_id
            )
            named = named | (
                (parent_id != 0)
                & (parent_id == claimant_id)
                & ((home < 0) | home_is_claimant)
            )
    return claimed_elsewhere, claimed_elsewhere & named
