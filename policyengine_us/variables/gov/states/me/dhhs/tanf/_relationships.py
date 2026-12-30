import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


def spouse_in_unit(person, period, member):
    """Identify a filer whose spouse participates in this home."""
    year = period.this_year
    # A marital unit holds a married couple. Tax roles can pair adults who
    # aren't married, and a couple can file two returns.
    couple = person.marital_unit.nb_persons() == 2
    filer = person("is_tax_unit_head_or_spouse", year)
    adult = person("age_in_month", period) >= 18
    first, second = co_resident_parent_indices(person, year)
    index = np.arange(person.count)
    units = person.spm_unit.reference_entity.members_entity_id
    paired = np.zeros(person.count, dtype=bool)
    for other in group_member_indices(person.marital_unit):
        parent = (first == other) | (second == other)
        child = (first[other] == index) | (second[other] == index)
        paired |= (
            (other >= 0)
            & (units == units[other])
            & member[other]
            & adult[other]
            & filer[other]
            & (other != index)
            & couple
            & ~parent
            & ~child
        )
    return adult & filer & paired


def returns_with_shared_needs(person, period, units, member, supported):
    """Join the returns of two participating parents of a supported child."""
    returns = person.tax_unit.reference_entity.members_entity_id.copy()
    first, second = co_resident_parent_indices(person, period.this_year)
    shared = (
        supported
        & person("me_tanf_is_dependent_child", period)
        & (first >= 0)
        & (second >= 0)
        & member[first]
        & member[second]
        & (units[first] == units)
        & (units[second] == units)
        & (returns[first] != returns[second])
    )
    for child in np.flatnonzero(shared):
        kept, joined = returns[first[child]], returns[second[child]]
        returns[(units == units[child]) & (returns == joined)] = kept
    return returns


def support_groups(person, period, group, member, supported, adult, moves):
    """Assign one need to each supported person and identify the payers."""
    year = period.this_year
    partner = supported & spouse_in_unit(person, period, member)
    # Charge the need of a spouse who `moves` to the participating spouse's
    # return, even when the two file separately. Nobody else owes that need.
    other_group = person.marital_unit.sum(group) - group
    partner_group = np.where(partner & moves, other_group, group).astype(int)
    spouse = np.bincount(partner_group, partner, minlength=np.max(group) + 1) > 0
    married = person.marital_unit.any(partner) & ~partner
    dependent = person("me_tanf_is_dependent_child", period)
    caretaker = adult & is_parent_of_child_in_spm_unit(person, year, dependent)
    child = supported & ~partner & dependent & ~caretaker
    filer = person("is_tax_unit_head_or_spouse", year)
    payer = adult & member
    units = person.spm_unit.reference_entity.members_entity_id
    # Named parents take precedence over whoever claims the child. The
    # parent must participate and live in this SPM unit. Two participating
    # parents share one group even if they file separately.
    named = has_parent_ids(person, year)
    first, second = co_resident_parent_indices(person, year)
    linked = np.zeros(person.count, dtype=bool)
    child_group = np.full(person.count, -1, dtype=int)
    for parent in (first, second):
        match = child & (parent >= 0) & payer[parent] & (units[parent] == units)
        assign = match & (child_group < 0)
        child_group[assign] = group[parent[assign]]
        linked[parent[match & (group[parent] == child_group)]] = True

    # For a child without ids, prefer known parents on this return. Where
    # the entries give no further relationship, retain the established
    # head/spouse proxy, excluding a grandparent raising a grandchild.
    known = possible_parent(person, year)
    fallback = filer & ~person("is_grandparent_raising_grandchild", year)
    parent = payer & np.where(np.bincount(group, known)[group] > 0, known, fallback)
    related = person("is_related_to_head_or_spouse", year)
    unnamed = child & ~named & related & (np.bincount(group, parent)[group] > 0)
    child_group[unnamed] = group[unnamed]
    responsible = (
        linked
        | (parent & (np.bincount(group, unnamed)[group] > 0))
        | (payer & filer & spouse[group])
    )
    children = np.bincount(child_group[child_group >= 0], minlength=spouse.size)
    # Named parents, and whoever files with them, support the child. A child
    # without IDs counts for each parent here, and one with a blank ID also for
    # whoever claims the child.
    returns = person.tax_unit.reference_entity.members_entity_id
    complete = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    own_children = np.zeros(person.count, dtype=int)
    for other in group_member_indices(person.spm_unit):
        claims = returns[other] == returns
        own = ~named[other] | (~complete[other] & claims)
        for parent in (first[other], second[other]):
            own |= (parent >= 0) & (returns[parent] == returns)
        own_children += (other >= 0) & (child_group[other] == group) & own
    return responsible, children, spouse, own_children, married


def annual_child_support(spm_unit, period):
    """Rule 120A IV D(7). Support belongs to the child, even if paid to a parent."""
    person = spm_unit.members
    year = period.this_year
    support = person("child_support_received", year).astype(float)
    member = person("me_tanf_is_assistance_unit_member", period)
    if np.all(member):
        return spm_unit.sum(support)
    child = person("me_tanf_is_dependent_child", period)
    # A student may also be a parent. Only look for an included child on
    # that student's own return in this SPM unit, or a child linked by id.
    filer = person("is_tax_unit_head_or_spouse", year)
    included = member & child & ~filer
    parent = is_parent_of_child_in_spm_unit(person, year, included)
    units = spm_unit.members_entity_id
    unnamed = included & ~has_parent_ids(person, year)
    for other in group_member_indices(person.tax_unit):
        parent |= filer & (other >= 0) & (units[other] == units) & unnamed[other]
    return spm_unit.sum(np.where(member | ~child | parent, support, 0))
