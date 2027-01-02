"""Medicaid MAGI household membership from parent links."""

import numpy as np

from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_claimed_by_absent_parent,
    medicaid_external_claimed_sum,
    medicaid_in_current_tax_household,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
    medicaid_step_parent_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    group_member_indices,
    household_has_parent_ids,
    household_member_indices,
    linked_child_count,
    unlinked_parent,
)
from policyengine_us.variables.household.demographic.person.dependent_lives_with_spouse import (
    inferred_shared_home,
)
from policyengine_us.variables.household.demographic.tax_unit._head_or_spouse_candidates import (
    head_or_spouse_candidates,
)


def dependent_spouse_residence(person, period):
    """Restore the ordinary marriage test only for omitted person-years."""
    # Import locally because income eligibility itself uses household income.
    from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
        _entered,
    )

    name = "dependent_lives_with_spouse"
    answer = person(name, period)
    entered = _entered(person, name, period)
    if entered is None or np.all(entered):
        return answer
    inferred = person("is_tax_unit_dependent", period) & inferred_shared_home(
        person, period
    )
    return np.where(entered, answer, inferred)


def claimed_spouse_index(person, period):
    """Row of each dependent's co-resident spouse whom another return claims, or -1.

    Each spouse is a dependent on a different return and lives with the other
    (dependent_lives_with_spouse). As in _spouse_rule, they share a family.
    """
    spouse = np.full(person.count, -1, dtype=int)
    applies = (
        person("is_tax_unit_dependent", period)
        & ~person("medicaid_has_known_claiming_tax_unit", period)
        & dependent_spouse_residence(person, period)
    )
    if not np.any(applies):
        return spouse
    own_index = np.arange(person.count)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    family = person.family.reference_entity.members_entity_id
    home = person.household.reference_entity.members_entity_id
    for member in group_member_indices(person.marital_unit):
        shown = (
            (member >= 0)
            & (member != own_index)
            & applies
            & applies[member]
            & (tax_unit[member] != tax_unit)
            & (family[member] == family)
            & (home[member] == home)
        )
        spouse = np.where(shown, member, spouse)
    return spouse


def _shared_child(person, period, in_law_unit, spouse):
    """Identify the sole remaining child of an otherwise excluded filer."""
    reported = person("own_children_in_household", period)
    dependent = person("is_tax_unit_dependent", period)
    step = medicaid_step_parent_index(person, period)
    explained = linked_child_count(person, period) + np.bincount(
        step[step >= 0], minlength=person.count
    )
    available = (
        (reported == explained + 1)
        & (reported > person.tax_unit.sum(dependent))
        & person("is_tax_unit_head_or_spouse", period)
    )
    target = np.full(person.count, -1, dtype=int)
    if not np.any(available):
        return target
    first, second = co_resident_parent_indices(person, period)
    family = person.family.reference_entity.members_entity_id
    unit = person.tax_unit.reference_entity.members_entity_id
    age = person("age", period)
    open_slot = (person("parent_1_id", period) == 0) | (
        person("parent_2_id", period) == 0
    )
    eligible = (
        dependent
        & ~has_parent_ids(person, period)
        & (person.marital_unit.nb_persons() == 1)
        & (age < person.tax_unit.max(np.where(spouse >= 0, age, 0)))
        & person("medicaid_non_filer_child_age_eligible", period)
    )
    own = np.arange(person.count)
    count = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        possible = (
            available
            & (member >= 0)
            & open_slot[member]
            & (family == family[member])
            & (age >= age[member] + PARENT_AGE_GAP)
            & (first[member] != own)
            & (second[member] != own)
            & (step[member] != own)
        )
        count += possible
        target = np.where(
            possible & eligible[member] & (in_law_unit[member] == unit), member, target
        )
    unique = (count == 1) & (target >= 0)
    candidates = np.bincount(target[unique], minlength=person.count)
    return np.where(unique & (candidates[target] == 1), target, -1)


def in_law_rule(person, period):
    """Return a test of whether one person is an in-law, not a parent, of another.

    When two returns each claim one spouse of a married couple
    (claimed_spouse_index), the filers of each are presumed to be the parents
    of the spouse they claim. So without parent ids they aren't presumed to be
    parents of the other spouse, or of anyone else whom the other return
    claims. Nor is such a filer's own spouse on a third return, or the
    person's spouse. Parent ids decide first: callers use this only for people
    without ids. A younger child can be shared when a reported count
    leaves exactly one place and the links identify just one candidate.
    """
    spouse = claimed_spouse_index(person, period)
    if not np.any(spouse >= 0):
        return lambda parent, child: np.zeros(person.count, dtype=bool)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    # The return that claims the person's spouse or, for a person without one,
    # the spouse of another dependent on the person's return.
    in_law_unit = np.where(spouse >= 0, tax_unit[spouse], -1)
    in_law_unit = np.where(spouse >= 0, in_law_unit, person.tax_unit.max(in_law_unit))
    filer_unit = np.where(person("is_tax_unit_head_or_spouse", period), tax_unit, -1)
    couple = person.marital_unit
    partner_unit = np.where(
        couple.nb_persons() == 2, couple.sum(filer_unit) - filer_unit, -1
    )

    shared = _shared_child(person, period, in_law_unit, spouse)

    def is_in_law(parent, child):
        unit = in_law_unit[child]
        return (
            (unit >= 0)
            & (shared[parent] != child)
            & (
                (filer_unit[parent] == unit)
                | (partner_unit[parent] == unit)
                | (spouse[child] == parent)
            )
        )

    return is_in_law


def _unflagged_resident_spouse(person, period):
    """Identify spouses on different returns without relying on parent links.

    A default marital unit alone can pair unrelated people. Require a married
    family or a cohabitation flag on the other return (42 CFR 435.603(f)(4)).
    """
    flagged = person.tax_unit("cohabitating_spouses", period)
    head = person("is_tax_unit_head", period)
    candidate = (
        head
        & ~flagged
        & (person.marital_unit.nb_persons() == 2)
        & (person.tax_unit("head_spouse_count", period) == 1)
        & ~household_has_parent_ids(person, period)
    )
    if period.start.year < 2014 or not np.any(candidate):
        return np.zeros(person.count, dtype=bool)
    family = person.family.reference_entity.members_entity_id
    married = person.family("is_married", period)
    resident = person.tax_unit("files_apart_from_resident_spouse", period)
    own = np.arange(person.count)
    found = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.marital_unit):
        found |= (
            candidate
            & resident
            & (member >= 0)
            & (member != own)
            & head[member]
            & (flagged[member] | (married & (family == family[member])))
        )
    return found


def medicaid_non_filer_fallback_sum(person, period, values, spouse_sum, income=False):
    """Deduplicate the existing family proxy when parent links are absent.

    Keep the proxy's family-level parent and child groups, and its tax-role
    and cohabiting-spouse channels. The applicant and spouse take precedence
    over relatives; parents take precedence over child-age relatives. For
    income, keep own/spouse amounts signed, remaining parents netted within
    each marital unit and floored, and remaining children's positive amounts.
    ``spouse_sum`` retains the caller's fallback for an unidentified spouse.

    ``spouse_sum`` counts the other head or spouse of a joint return
    (head_spouse_count 2), or a flagged spouse on a separate return.
    Add an unflagged resident spouse on another return here. A head or
    spouse on the same return that isn't joint, such as
    an inferred spouse under a supplied HEAD_OF_HOUSEHOLD filing status, has
    no spouse here, so a child-age partner still counts once as a relative.
    ``spouse_sum`` leaves out the spouse whom claimed_spouse_index finds for a
    dependent, so this adds them. In-laws (in_law_rule) aren't relatives.
    """
    values = np.asarray(values, dtype=np.float64)
    total = values + spouse_sum
    own = np.arange(person.count)
    child = person("medicaid_non_filer_child_age_eligible", period)
    parent = person("is_parent", period)
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    head_spouse_count = person.tax_unit("head_spouse_count", period)
    joint = head_or_spouse & (head_spouse_count == 2)
    separate = (
        person.tax_unit("cohabitating_spouses", period)
        & (head_spouse_count == 1)
        & (head_or_spouse | person("claimed_as_dependent_on_another_return", period))
    )
    # Include the spouse once, before removing spouses from relative groups.
    inferred = _unflagged_resident_spouse(person, period)
    separate |= inferred
    spouse = np.full(person.count, -1, dtype=int)
    matches = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.tax_unit):
        included = (member >= 0) & (member != own) & joint & head_or_spouse[member]
        spouse = np.where(included, member, spouse)
        matches = matches + included
    for member in group_member_indices(person.marital_unit):
        included = (member >= 0) & (member != own) & separate
        total += np.where(included & inferred, values[member], 0)
        spouse = np.where(included, member, spouse)
        matches = matches + included
    # A larger, ambiguous group cannot identify which member is the spouse.
    spouse = np.where(matches == 1, spouse, -1)
    claimed_spouse = np.where(spouse < 0, claimed_spouse_index(person, period), -1)
    total = total + np.where(claimed_spouse >= 0, values[claimed_spouse], 0)
    spouse = np.where(claimed_spouse >= 0, claimed_spouse, spouse)
    is_in_law = in_law_rule(person, period)

    if income:
        marital_unit = person.marital_unit.reference_entity.members_entity_id
        parent_income = person.marital_unit.sum(parent * values)
        parent_count = person.marital_unit.sum(parent)

    for member in group_member_indices(person.family):
        included = (member >= 0) & (member != own) & (member != spouse)
        relative_parent = child & parent[member] & ~is_in_law(member, own)
        relative_child = child[member] & ~relative_parent & ~is_in_law(own, member)
        if income:
            # Exclude direct members before netting the remaining parents;
            # otherwise a young parent/spouse contributes in both groups.
            own_parent = parent & (marital_unit == marital_unit[member])
            spouse_parent = (
                (spouse >= 0)
                & parent[spouse]
                & (marital_unit[spouse] == marital_unit[member])
            )
            remaining_income = (
                parent_income[member]
                - own_parent * values
                - spouse_parent * values[spouse]
            )
            remaining_count = (
                parent_count[member]
                - own_parent.astype(int)
                - spouse_parent.astype(int)
            )
            parent_share = np.divide(
                np.maximum(0, remaining_income),
                remaining_count,
                out=np.zeros(person.count),
                where=remaining_count > 0,
            )
            amount = np.where(
                relative_parent, parent_share, np.maximum(0, values[member])
            )
        else:
            amount = values[member]
        total = total + np.where(
            included & (relative_parent | relative_child), amount, 0
        )
    return total


def _shares_parent_id(parent_1, parent_2, member):
    """Whether each person shares a nonzero parent id with a co-resident."""
    return (
        (parent_1 != 0)
        & ((parent_1 == parent_1[member]) | (parent_1 == parent_2[member]))
    ) | (
        (parent_2 != 0)
        & ((parent_2 == parent_1[member]) | (parent_2 == parent_2[member]))
    )


def _shares_co_resident_parent(first, second, member):
    """Whether each person shares a co-resident parent row with a co-resident."""
    return ((first >= 0) & ((first == first[member]) | (first == second[member]))) | (
        (second >= 0) & ((second == first[member]) | (second == second[member]))
    )


def _spouse_rule(person, period, first, second):
    """Return a test of whether a co-resident is each person's spouse.

    ``first`` and ``second`` are the co-resident parent rows
    (medicaid_parent_indices). A spouse is a
    co-resident partner in a two-person marital unit (PE's spouse
    convention), whatever either partner's tax role, or the other head or
    spouse of a joint return. A joint return or a cohabiting-spouses flag on
    either partner's tax unit shows the marriage. Otherwise the partners must
    share a family and no parent id, since PE puts everyone in one marital
    unit when a situation omits marital units. People linked as parent and
    child are never spouses.
    """
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    family = person.family.reference_entity.members_entity_id
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    head_spouse_count = person.tax_unit("head_spouse_count", period)
    joint = head_or_spouse & (head_spouse_count == 2)
    married = person.marital_unit.nb_persons() == 2
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    cohabiting = person.tax_unit("cohabitating_spouses", period)
    own_index = np.arange(person.count)

    def is_spouse(member):
        names_applicant = (first[member] == own_index) | (second[member] == own_index)
        named_by_applicant = (first == member) | (second == member)
        partner = married & (marital_unit[member] == marital_unit)
        return (
            (member != own_index)
            & ~names_applicant
            & ~named_by_applicant
            & (
                (joint & head_or_spouse[member] & (tax_unit[member] == tax_unit))
                | (partner & (cohabiting | cohabiting[member]))
                | (
                    partner
                    & (family[member] == family)
                    & ~_shares_parent_id(parent_1, parent_2, member)
                )
            )
        )

    return is_spouse


def _count_is_filled(person, period, first, second):
    """Whether children matched by a reported count account for all of it.

    ``first`` and ``second`` are medicaid_parent_indices. No other child in
    the family is then left for the parent whom the count identified.
    """
    step = medicaid_step_parent_index(person, period)
    matched = np.zeros(person.count, dtype=bool)
    children = np.zeros(person.count, dtype=int)
    for named, parent in zip(
        co_resident_parent_indices(person, period), (first, second)
    ):
        children += np.bincount(parent[parent >= 0], minlength=person.count)
        matched[parent[(parent >= 0) & (named < 0) & (step < 0)]] = True
    return matched & (children >= person("own_children_in_household", period))


def medicaid_non_filer_member_sum(person, period, values):
    """Sum ``values`` once over each person's MAGI non-filer household.

    Callers use this in households with parent links and
    medicaid_non_filer_fallback_sum elsewhere. Under 42 CFR 435.603(f)(3) the
    household is the individual and, if living with the individual, (i) the
    spouse, (ii) the individual's children under the age limit and (iii) for
    an individual under the age limit, their parents and their siblings under
    the age limit. Each pair of co-residents is tested once, so each member
    counts once in size, income and expected children.

    Links identify parents, children and siblings. Parents are
    medicaid_parent_indices: the co-resident parents the ids name, plus the
    established spouse of a lone named co-resident parent, since 42 CFR
    435.603(b) counts step relatives. Remaining child counts can identify
    a second parent for one child or a complete set of children with blank
    slots after accounting for a reported parent of the filer or spouse.
    Several slots are filled only if younger adults in the same family
    at home cannot explain the remaining count. Parent IDs settle doubts.
    Siblings share a nonzero parent id,
    including an absent parent's, or a co-resident parent, including an
    inferred step parent. A child-age person without ids is unlinked.
    The original family-level proxy still relates unlinked children
    to each other and to unlinked parents in their family (parents some of
    whose children no id names, unless matched children fill the count).
    So a parent that a child count reports is
    never erased, though moving a household onto this rule can remove another
    family's legacy over-count, such as an adult's child-age sibling.
    The proxy leaves out in-laws (in_law_rule).

    Spouses follow _spouse_rule.

    Values accumulate in float64; variable storage rounds the result.
    """
    values = np.asarray(values, dtype=np.float64)
    total = np.zeros(person.count, dtype=np.float64)
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    if not np.any((parent_1 != 0) | (parent_2 != 0)):
        return total

    child = person("medicaid_non_filer_child_age_eligible", period)
    unlinked_child = child & ~has_parent_ids(person, period)
    # The parent at home of a child whom the absent parent claims may list a
    # younger child without ids. A count of zero is then a blank, not a count.
    # The same holds for a child whose other parent only a count shows.
    first, second = medicaid_parent_indices(person, period)
    named_first, named_second = co_resident_parent_indices(person, period)
    counted = (first != named_first) | (second != named_second)
    counted &= medicaid_step_parent_index(person, period) < 0
    claimed = medicaid_claimed_by_absent_parent(person, period) | counted
    # Another home's role entries can leave this return without a filer.
    # Infer the oldest candidate and the next oldest outside Medicaid's
    # child age range so a dependent grandmother cannot displace the parent.
    filer = person("is_tax_unit_head_or_spouse", period)
    missing_filer = ~person.tax_unit.any(filer)
    if np.any(missing_filer):
        age = person("age", period)
        candidate = head_or_spouse_candidates(person, period)
        head = person.get_rank(person.tax_unit, -age, candidate) == 0
        other = candidate & ~head & ~child
        spouse = person.get_rank(person.tax_unit, -age, other) == 0
        filer = filer | (missing_filer & (head | spouse))
    # A child whom the return claims from another one counts as listed on it.
    claimed_from_another = medicaid_external_claimed_sum(
        person, period, person.tax_unit("tax_unit_id", period), unlinked_child
    )
    has_blank_count = (
        filer
        & (person("own_children_in_household", period) == 0)
        & (linked_child_count(person, period, claimed) > 0)
        & (person.tax_unit.any(unlinked_child & ~filer) | (claimed_from_another > 0))
    )
    unlinked_parents = has_blank_count | (
        unlinked_parent(person, period)
        & ~_count_is_filled(person, period, first, second)
    )
    family = person.family.reference_entity.members_entity_id

    def unlinked_parent_family(parent):
        # Family of a linked parent who is also an unlinked parent.
        return np.where((parent >= 0) & unlinked_parents[parent], family[parent], -1)

    parent_family_1 = unlinked_parent_family(first)
    parent_family_2 = unlinked_parent_family(second)

    is_spouse = _spouse_rule(person, period, first, second)
    is_in_law = in_law_rule(person, period)

    own_index = np.arange(person.count)
    for member in household_member_indices(person):
        is_self = member == own_index
        same_family = family[member] == family
        names_applicant = (first[member] == own_index) | (second[member] == own_index)
        named_by_applicant = (first == member) | (second == member)
        shares_parent = _shares_parent_id(
            parent_1, parent_2, member
        ) | _shares_co_resident_parent(first, second, member)
        spouse = is_spouse(member)
        own_child = child[member] & (
            names_applicant
            | (
                unlinked_parents
                & unlinked_child[member]
                & same_family
                & ~is_in_law(own_index, member)
            )
        )
        parent = child & (
            named_by_applicant
            | (
                unlinked_child
                & unlinked_parents[member]
                & same_family
                & ~is_in_law(member, own_index)
            )
        )
        sibling = (
            child
            & child[member]
            & ~is_self
            & (
                shares_parent
                | (
                    unlinked_child[member]
                    & (
                        (parent_family_1 == family[member])
                        | (parent_family_2 == family[member])
                    )
                )
                | (
                    unlinked_child
                    & (
                        (parent_family_1[member] == family)
                        | (parent_family_2[member] == family)
                    )
                )
                | (unlinked_child & unlinked_child[member] & same_family)
            )
        )
        included = (member >= 0) & (is_self | spouse | own_child | parent | sibling)
        total += np.where(included, values[member], 0.0)
    return total


def medicaid_tax_dependent_spouse_sum(person, period, values):
    """Sum ``values`` over a tax dependent's spouse missing from their tax household.

    Callers add this to the tax-household branch. Under 42 CFR
    435.603(f)(2) a tax dependent's household is the household of the
    taxpayer claiming them, and under (f)(4) each spouse of a married couple
    living together is in the other's household even when one is claimed as
    a dependent. The tax-household branch counts the members of the claiming
    tax unit, the people that unit claims from other units and a separately
    filing spouse of its head or spouse (the cohabiting-spouses flag, or
    medicaid_filer_spouse_sum). A listed spouse claimed elsewhere may
    still be missing. The spouse can also file a separate return without
    being a dependent, so the narrower in-law test does not apply here.

    Values accumulate in float64.
    """
    values = np.asarray(values, dtype=np.float64)
    tax_rules = ~person("medicaid_uses_non_filer_rules", period)
    total = np.zeros(person.count, dtype=np.float64)

    tax_unit = person.tax_unit.reference_entity.members_entity_id
    tax_unit_id = person.tax_unit("tax_unit_id", period)
    known_claim = person("medicaid_has_known_claiming_tax_unit", period)
    claiming_tax_unit_id = person("medicaid_claiming_tax_unit_id", period)
    claimed_elsewhere = known_claim & (claiming_tax_unit_id != tax_unit_id)
    # The tax unit whose household the tax-household branch gives each person.
    household_tax_unit_id = np.where(known_claim, claiming_tax_unit_id, tax_unit_id)
    # A head or spouse whose tax household is their own unit's keeps that
    # unit's cohabiting-spouses channel for their own spouse.
    dependent = person("medicaid_is_tax_dependent", period) & (
        claimed_elsewhere | ~person("is_tax_unit_head_or_spouse", period)
    )
    # A default marital unit pairing a dependent with their own filer
    # does not establish a marriage. A claimed head can be a joint filer.
    listed = person("is_tax_unit_dependent", period)
    lives_together = dependent_spouse_residence(person, period)
    married = ~person("is_separated", period) & (~listed | lives_together)
    applies = dependent & tax_rules & married & (person.marital_unit.nb_persons() == 2)
    if not np.any(applies):
        return total

    first, second = medicaid_parent_indices(person, period)
    is_spouse = _spouse_rule(person, period, first, second)
    counted = medicaid_in_current_tax_household(person, period)
    for member in household_member_indices(person):
        on_return = np.where(
            known_claim,
            tax_unit_id[member] == claiming_tax_unit_id,
            tax_unit[member] == tax_unit,
        )
        in_tax_household = (on_return & counted[member]) | (
            claimed_elsewhere[member]
            & (claiming_tax_unit_id[member] == household_tax_unit_id)
        )
        included = (
            (member >= 0)
            & applies
            & married[member]
            & is_spouse(member)
            & ~in_tax_household
        )
        total += np.where(included, values[member], 0.0)
    return total


def medicaid_filer_spouse_sum(person, period, values):
    """Correct a head's or spouse's tax-household spouse membership.

    Callers add each tax unit's total of this to every member's tax household,
    before claimants elsewhere look that household up. Under 42 CFR
    435.603(f)(1) a taxpayer's household is the taxpayer and the dependents
    they claim, (f)(4) adds a spouse the taxpayer lives with whether or not
    they file jointly, and under (f)(2) a dependent's household is the
    claiming taxpayer's. With parent links or a known resident spouse, _spouse_rule
    identifies the co-resident spouse. Without a cohabiting-spouses flag,
    add their values only when they are missing from the tax household.

    The single-head flagged channel already adds a separately filing spouse.
    When that spouse is on the same return or claimed into it from another
    unit, subtract their values to cancel the flag's duplicate contribution.
    Otherwise keep that channel alone. If no spouse can be identified, the
    original flag fallback remains. The correction is zero for everyone else.

    Signed values accumulate in float64.
    """
    values = np.asarray(values, dtype=np.float64)
    total = np.zeros(person.count, dtype=np.float64)
    flagged = person.tax_unit("cohabitating_spouses", period) & (
        person.tax_unit("head_spouse_count", period) == 1
    )
    applies = (
        household_has_parent_ids(person, period)
        & person("is_tax_unit_head_or_spouse", period)
    ) | _unflagged_resident_spouse(person, period)
    if not np.any(applies):
        return total

    tax_unit = person.tax_unit.reference_entity.members_entity_id
    tax_unit_id = person.tax_unit("tax_unit_id", period)
    claiming_tax_unit_id = person("medicaid_claiming_tax_unit_id", period)
    claimed_elsewhere = person("medicaid_has_known_claiming_tax_unit", period) & (
        claiming_tax_unit_id != tax_unit_id
    )
    first, second = medicaid_parent_indices(person, period)
    is_spouse = _spouse_rule(person, period, first, second)
    for member in household_member_indices(person):
        in_tax_household = (tax_unit[member] == tax_unit) | (
            claimed_elsewhere[member] & (claiming_tax_unit_id[member] == tax_unit_id)
        )
        included = (member >= 0) & applies & is_spouse(member)
        adjustment = (~flagged & ~in_tax_household).astype(int) - (
            flagged & in_tax_household
        ).astype(int)
        total += np.where(included, adjustment * values[member], 0.0)
    return total
