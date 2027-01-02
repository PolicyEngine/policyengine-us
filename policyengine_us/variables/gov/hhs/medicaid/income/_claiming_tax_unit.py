from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    tax_unit_parent_indices,
)


NO_MEDICAID_CLAIMING_TAX_UNIT_ID = 0


def no_parent_entries(person, period):
    return ~person.tax_unit.any(
        has_parent_ids(person, period)
        | (person("own_children_in_household", period) > 0)
    )


def likely_different_generations(person, period):
    """With missing links, use an 18-year gap unless either adult is a partner."""
    head = person("is_tax_unit_head", period)
    age = person("age", period)
    gap = np.abs(person.tax_unit.max(head * age) - age)
    partner = person("is_unmarried_partner_of_household_head", period)
    return (gap >= 18) & ~partner & ~person.tax_unit.any(head & partner)


def child_of_listed_partner_and_filer(person, period):
    """Identify the only child when just the filer's partner is named."""
    first, second = co_resident_parent_indices(person, period)
    named = np.maximum(first, second)
    partner = person("is_unmarried_partner_of_household_head", period)
    candidate = (
        (named >= 0)
        & partner[named]
        & ((person("parent_1_id", period) == 0) | (person("parent_2_id", period) == 0))
        & person("is_tax_unit_dependent", period)
        & person("medicaid_non_filer_child_age_eligible", period)
    )
    if not np.any(candidate):
        return candidate

    # The two counts can only refer to this child. Do not infer a link
    # across returns, or when an adult's own parent ID explains a count.
    own = person("own_children_in_household", period)
    head = person("is_tax_unit_head", period)
    home_head = person("is_household_head", period)
    filer = head & (home_head | ~person.household.any(home_head))
    unit = person.tax_unit.reference_entity.members_entity_id
    home = person.household.reference_entity.members_entity_id
    claims = person.filled_array(False)
    for member in group_member_indices(person.tax_unit):
        claims |= (
            (member >= 0) & filer[member] & (home[member] == home) & (own[member] == 1)
        )
    return (
        candidate
        & claims
        & (person.household.nb_persons() == 3)
        & (unit[named] == unit)
        & person("medicaid_listed_claim_fails", period)[named]
        & (own[named] == 1)
        & ~person.household.any(~candidate & has_parent_ids(person, period))
    )


def one_child_each(person, period, claimed_child):
    """Both adults report one child and no ID explains either count."""
    own = person("own_children_in_household", period)
    head = person("is_tax_unit_head", period)
    return (
        (person.tax_unit.sum(claimed_child) == 1)
        & (person.tax_unit.sum(person("is_tax_unit_dependent", period)) == 2)
        & (own == 1)
        & (person.tax_unit.max(head * own) == 1)
        & ~person.tax_unit.any(has_parent_ids(person, period))
    )


def shares_claimed_children(person, period, claimed_child):
    # Even across generations, infer a second parent if their count
    # covers all the children and the head's exceeds the older dependents.
    own = person("own_children_in_household", period)
    children = person.tax_unit.sum(claimed_child)
    grown = person.tax_unit.sum(
        person("is_tax_unit_dependent", period) & ~claimed_child
    )
    filer_own = person.tax_unit.max(person("is_tax_unit_head", period) * own)
    # The filer's count may refer to the grown dependent instead.
    only_child = one_child_each(
        person, period, claimed_child
    ) & ~likely_different_generations(person, period)
    return only_child | ((own > 0) & (own >= children) & (filer_own > grown))


def listed_parent_child(person, period):
    # IRC 152(c)(3)(A) includes full-time students through age 23 even
    # where the state's Medicaid non-filer child age limit is lower.
    return person("is_tax_unit_dependent", period) & (
        person("medicaid_non_filer_child_age_eligible", period)
        | person("is_qualifying_child_dependent", period)
    )


def listed_student_household(person, period, values, household):
    """Use the new return for a student outside the non-filer age range."""
    claimed = person("medicaid_claimed_by_listed_parent", period)
    student = claimed & ~person("medicaid_non_filer_child_age_eligible", period)
    if not np.any(student):
        return household
    parent = person("medicaid_listed_adult_must_file", period) & ~person(
        "medicaid_listed_adult_files_alone", period
    )
    new_return = parent | claimed
    unique = person.tax_unit.sum(parent) == 1
    # Under 42 CFR 435.603(f)(2)(ii) a younger sibling still counts
    # on the return but uses both parents for their own household.
    both_parents = person(
        "medicaid_tax_dependent_exception_living_with_both_parents", period
    )
    return where(
        unique & person.tax_unit.any(student) & new_return & ~both_parents,
        person.tax_unit.sum(values * new_return),
        household,
    )


def possible_second_parent(person, period, failed):
    """Retain the old tax total for a child naming just the head."""
    from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
        _entered,
    )

    first, second = co_resident_parent_indices(person, period)
    head = person("is_tax_unit_head", period)
    named = np.maximum(first, second)
    first_id = person("parent_1_id", period)
    second_id = person("parent_2_id", period)
    child = (
        (named >= 0)
        & head[named]
        & ((first_id == 0) | (second_id == 0) | (first_id == second_id))
        & person("is_tax_unit_dependent", period)
        & person("medicaid_non_filer_child_age_eligible", period)
    )
    if not np.any(child):
        return child
    entered = _entered(person, "own_children_in_household", period)
    candidate = failed & (person.tax_unit.sum(failed) == 1)
    if entered is not None:
        candidate &= ~entered | (person("own_children_in_household", period) > 0)
    home = person.household.reference_entity.members_entity_id
    possible = person.filled_array(False)
    for member in group_member_indices(person.tax_unit):
        related = (
            (first[named] == member)
            | (second[named] == member)
            | (first[member] == named)
            | (second[member] == named)
        )
        possible |= (
            (member >= 0) & candidate[member] & (home[member] == home) & ~related
        )
    return child & possible


def listed_parent_adjustment(person, period, values, member_values=None):
    """Adjust the shared tax total for each applicant under 435.603(f)."""
    failed = person("medicaid_listed_claim_fails", period)
    if not np.any(failed):
        return 0
    # A child claimed by the listed parent still counts in their own sum.
    claimed = person("medicaid_claimed_by_listed_parent", period)
    removed = person.tax_unit.sum(
        values * claimed * medicaid_in_current_tax_household(person, period)
    )
    adjustment = where(claimed, 0, -removed)
    dependent = person("is_tax_unit_dependent", period)
    unlinked_child = (
        dependent
        & person("medicaid_non_filer_child_age_eligible", period)
        & ~has_parent_ids(person, period)
    )
    possible = possible_second_parent(person, period, failed)
    adjustment += possible * person.tax_unit.sum(values * failed)
    if not np.any(unlinked_child):
        return adjustment

    # Without links, preserve both likely parents for the child. A head
    # reporting all dependents as children identifies siblings instead.
    head = person("is_tax_unit_head", period)
    age = person("age", period)
    partner = np.abs(person.tax_unit.max(head * age) - age) < PARENT_AGE_GAP
    head_count = person.tax_unit.max(head * person("own_children_in_household", period))
    # Under (f)(2)(i) and (f)(3), even if the grandparent can claim
    # the child, the child counts the resident parent instead.
    listed_parent = (
        failed
        & one_child_each(person, period, unlinked_child)
        & likely_different_generations(person, period)
    )
    grandchild = unlinked_child & person.tax_unit.any(listed_parent)
    # A resident parent's earnings count even below the filing limit.
    if member_values is None:
        member_values = values
    adjustment += grandchild * person.tax_unit.sum(
        member_values * listed_parent - values * head
    )
    restore = (
        failed
        & ~listed_parent
        & where(
            partner,
            no_parent_entries(person, period),
            ~person("medicaid_listed_adult_must_file", period)
            & (head_count < person.tax_unit.sum(dependent)),
        )
    )
    return adjustment + unlinked_child * person.tax_unit.sum(values * restore)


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


def _absent_parent_on_return(person, period):
    """A named parent files on this return from a different home."""
    home = person.household.reference_entity.members_entity_id
    filer = person("is_tax_unit_head_or_spouse", period)
    absent = np.zeros(person.count, dtype=bool)
    for parent in tax_unit_parent_indices(person, period):
        absent |= (parent >= 0) & filer[parent] & (home[parent] != home)
    return absent


def medicaid_in_current_tax_household(person, period):
    """Count the filer's dependents under 42 CFR 435.603(f)(1)."""
    known = person("medicaid_has_known_claiming_tax_unit", period)
    outside = person("claimed_as_dependent_on_another_return", period)
    exception = person("medicaid_tax_dependent_exception_non_custodial_parent", period)
    # From January 2014, (f)(2)(iii) changes the child's household. Keep
    # the child on an absent parent's return unless another claim overrides
    # it. With no evidence of that placement retain the resident default.
    if period.start.year >= 2014 and np.any(exception & ~known & ~outside):
        exception = exception & ~_absent_parent_on_return(person, period)
    claimed_elsewhere = person("is_tax_unit_dependent", period) & where(
        known,
        person("medicaid_claiming_tax_unit_id", period)
        != person.tax_unit("tax_unit_id", period),
        outside | exception,
    )
    # The filer doesn't count a listed adult whose claim fails the tax rules.
    return ~(claimed_elsewhere | person("medicaid_listed_claim_fails", period))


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


def medicaid_known_claim_by_named_parent(person, period, absent_only=False):
    """Resolve parent ids against a known claiming tax unit elsewhere.

    Returns two person arrays: whether a known claiming tax unit other than
    the person's own claims them, and whether that unit's head or spouse is a
    parent the person's ids name. An id matches the head's or spouse's
    person_id wherever they live, unless it names a co-resident, in which
    case that co-resident must be the head or spouse. Both are false for
    everyone when no parent id is set. With absent_only, match only the
    named parent who does not live with the child.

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
                & ((home < 0) | (home_is_claimant & (not absent_only)))
            )
    return claimed_elsewhere, claimed_elsewhere & named


def medicaid_claimed_by_absent_parent(person, period):
    """Apply (f)(2)(iii) only when one named parent lives with the child."""
    first, second = co_resident_parent_indices(person, period)
    one_home = (first >= 0) != (second >= 0)
    if not np.any(one_home):
        return one_home
    external, absent = medicaid_known_claim_by_named_parent(
        person, period, absent_only=True
    )
    # A joint claim by both parents is not a claim only by the absent
    # parent (1 TAC 366.1107(d)(3)). Without an ID use the listed return.
    resident = np.maximum(first, second)
    unit = person.tax_unit.reference_entity.members_entity_id
    on_return = where(
        person("medicaid_has_known_claiming_tax_unit", period),
        person.tax_unit("tax_unit_id", period)[resident]
        == person("medicaid_claiming_tax_unit_id", period),
        unit[resident] == unit,
    )
    resident_claims = on_return & person("is_tax_unit_head_or_spouse", period)[resident]
    current = person("is_tax_unit_dependent", period) & (
        person("medicaid_has_known_claiming_tax_unit", period)
        | ~person("claimed_as_dependent_on_another_return", period)
    )
    return (
        one_home
        & ~resident_claims
        & person("medicaid_non_filer_child_age_eligible", period)
        & where(external, absent, current & _absent_parent_on_return(person, period))
    )
