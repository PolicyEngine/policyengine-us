"""Medicaid MAGI parents: named parents, established spouses and reported children.

42 CFR 435.603(b) defines parents, children and siblings to include step
relatives. Ids often name a child's natural parents, one of whom lives
elsewhere, and leave out a step parent the child lives with. The inference here
is deliberately bounded:

- It applies only when the ids name exactly one distinct parent who lives with
  the person.
- The step parent is that parent's established co-resident spouse: the other
  head or spouse of a joint return, or the partner in a two-person marital unit
  whose tax unit (either partner's) carries the cohabiting-spouses flag. A
  two-person marital unit alone is not enough, since PE builds one marital unit
  for everyone when a situation omits marital units.
- From 2014 a count can fill a blank slot for a unique child or an entire
  unambiguous set. Named children, stepchildren and a reported filer or
  spouse use the count first. Fill several slots only if younger adults
  in the family at home cannot explain the remaining count. Parent IDs
  resolve ambiguity. The age gap estimates missing links, not eligibility.
  Nevada child care uses these same links to identify parents to check.
- An absent parent's id can rule out a match and settle another child's
  blank slot. Use ids to distinguish an aunt or grandmother from a parent
  when the counts cannot.
- Raw ids, including an absent parent's, are unchanged, so is_parent and
  sibling links through an absent parent's id are unaffected.

Larger parent graphs, such as a third co-resident parent or the step relatives
of a person whose ids name two co-resident parents, are not inferred.
"""

import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def medicaid_established_spouse_indices(person, period):
    """Row of each person's established co-resident spouse, or -1.

    A joint return or a two-person marital unit with the cohabiting-spouses
    flag on either partner's tax unit shows the marriage. Parent-child links
    rule out a candidate even when inferred tax roles suggest a marriage.
    A person with more than one such candidate has none.
    """
    first, second = co_resident_parent_indices(person, period)
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    joint = head_or_spouse & (person.tax_unit("head_spouse_count", period) == 2)
    married = person.marital_unit.nb_persons() == 2
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    cohabiting = person.tax_unit("cohabitating_spouses", period)
    own_index = np.arange(person.count)
    spouse = np.full(person.count, -1, dtype=int)
    candidates = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        # Tax roles can infer an adult child as the head's spouse. Raw
        # parent links rule out that marriage, as in _spouse_rule.
        names_applicant = (first[member] == own_index) | (second[member] == own_index)
        named_by_applicant = (first == member) | (second == member)
        shown = (
            (member >= 0)
            & (member != own_index)
            & ~names_applicant
            & ~named_by_applicant
            & (
                (joint & head_or_spouse[member] & (tax_unit[member] == tax_unit))
                | (
                    married
                    & (marital_unit[member] == marital_unit)
                    & (cohabiting | cohabiting[member])
                )
            )
        )
        spouse = np.where(shown, member, spouse)
        candidates += shown
    return np.where(candidates == 1, spouse, -1)


def medicaid_step_parent_index(person, period):
    """Row of each person's inferred co-resident step parent, or -1.

    When the ids name exactly one distinct parent the person lives with, this
    is that parent's established co-resident spouse, unless the spouse is the
    person or someone whose ids name the person as their parent.
    """
    first, second = co_resident_parent_indices(person, period)
    step = np.full(person.count, -1, dtype=int)
    one_parent = (first >= 0) != (second >= 0)
    if not np.any(one_parent):
        return step
    parent = np.where(first >= 0, first, second)
    spouse = medicaid_established_spouse_indices(person, period)
    step = np.where(one_parent, spouse[parent], -1)
    own_index = np.arange(person.count)
    names_person = (first[step] == own_index) | (second[step] == own_index)
    return np.where((step >= 0) & (step != own_index) & ~names_person, step, -1)


def medicaid_parent_indices(person, period):
    """Rows of each person's co-resident parents for Medicaid MAGI rules.

    Established step parents take precedence over reported child counts.
    Unresolved slots are -1.
    """
    first, second = co_resident_parent_indices(person, period)
    step = medicaid_step_parent_index(person, period)
    # MAGI household rules apply from January 2014 (42 CFR 435.603(a)(2),
    # (f)(2)(ii) and (f)(3), Ohio Admin. Code 5160:1-4-01(C)(4)).
    missing = (step < 0) & (
        ((first >= 0) & (person("parent_2_id", period) == 0))
        | ((second >= 0) & (person("parent_1_id", period) == 0))
    )
    if period.start.year >= 2014 and np.any(missing):
        # Local import because the non-filer household also uses this pair.
        from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
            in_law_rule,
        )

        # A child whose step parent the adult is explains the count as well as
        # a child who names the adult.
        explained = linked_child_count(person, period) + np.bincount(
            step[step >= 0], minlength=person.count
        )
        remaining = person("own_children_in_household", period) - explained
        family = person.family.reference_entity.members_entity_id
        # A child's claimant may be an aunt in a different family from
        # the named parent. A count cannot bridge those family groups.
        named = np.where(first >= 0, first, second)
        missing &= family == family[named]
        age = person("age", period)
        adult = person("is_adult", period)
        child = person("medicaid_non_filer_child_age_eligible", period)
        is_in_law = in_law_rule(person, period)
        own = np.arange(person.count)
        # Count from the adult's perspective. A child with no ids can also
        # explain the count, and so can a grown child, such as the parent whom
        # this child's id names, though we never fill a slot for either. The
        # blank slot can be a parent who lives here beside a step parent.
        possible = (person("parent_1_id", period) == 0) | (
            person("parent_2_id", period) == 0
        )
        # A reported parent has a child on this return even at a short age
        # gap. Reserve one count without identifying either spouse as the
        # child. An established link to either already uses that count.
        reported = person("is_parent_of_filer_or_spouse", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        unit = person.tax_unit.reference_entity.members_entity_id
        grown = np.zeros(person.count, dtype=int)
        linked = np.zeros(person.count, dtype=bool)
        if np.any(reported):
            for member in household_member_indices(person):
                on_return = (
                    reported
                    & (member >= 0)
                    & (member != own)
                    & filer[member]
                    & (unit[member] == unit)
                )
                linked |= on_return & (
                    (first[member] == own)
                    | (second[member] == own)
                    | (step[member] == own)
                )
                grown += on_return & possible[member]
        reserved = (grown > 0) & ~linked
        remaining -= reserved

        parents = []
        children = []
        younger_adults = np.zeros(person.count, dtype=int)
        removed_filer = np.zeros(person.count, dtype=bool)
        for member in household_member_indices(person):
            reserved_filer = reserved & filer[member] & (unit[member] == unit)
            # Even a small age difference is possible for an adopted child.
            # Count other adults before applying the matching age assumption.
            younger_adults += (
                (member >= 0)
                & adult[member]
                & (age[member] < age)
                & (family == family[member])
                & possible[member]
                & ~reserved_filer
            )
            match = (
                (remaining > 0)
                & adult
                & (member >= 0)
                & (member != own)
                & possible[member]
                & (family == family[member])
                & (age >= age[member] + PARENT_AGE_GAP)
                & (first[member] != own)
                & (second[member] != own)
                & (step[member] != own)
                & ~is_in_law(own, member)
            )
            removed_filer |= match & reserved_filer
            # With two possible filers the flag cannot distinguish them.
            match &= ~reserved_filer & ~(reserved & (grown > 1))
            parents.append(own[match])
            children.append(member[match])

        parent = np.concatenate(parents)
        target = np.concatenate(children)
        count = np.bincount(parent, minlength=person.count)
        eligible = missing & child
        # Keep the single-child inference. For siblings every possible
        # child must have a fillable slot and need the same unique adult.
        # Preserve an existing single match. A match made unique by
        # reserving the filer needs the same evidence as a sibling set.
        needs_child = remaining > younger_adults
        single = (count == 1) & (~removed_filer | needs_child)
        complete = (count > 1) & (count == remaining) & needs_child
        complete[parent[~eligible[target]]] = False
        claims = np.bincount(target[single[parent]], minlength=person.count)
        alternatives = np.bincount(target, minlength=person.count)
        complete[parent[alternatives[target] > 1]] = False
        assign = eligible[target] & (
            (single[parent] & (claims[target] == 1)) | complete[parent]
        )
        step[target[assign]] = parent[assign]

    fill_first = (first < 0) & (step >= 0)
    fill_second = (first >= 0) & (second < 0) & (step >= 0)
    return np.where(fill_first, step, first), np.where(fill_second, step, second)
