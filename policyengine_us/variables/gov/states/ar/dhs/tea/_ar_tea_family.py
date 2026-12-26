"""Who belongs to an Arkansas TEA family, from the relationships a run gives.

A parent id decides who a child's parent is. Without ids, the parents are the
adult head and spouse of the child's tax unit, and anyone in the SPM unit who has more
own children than their ids and their own return show. When one id is left out,
someone who reports an own child whom nothing else shows is the other parent. When
both ids name people who live elsewhere, the head and spouse are caretaker
relatives, not parents.
"""

import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    is_parent_of_any,
    linked_child_count,
    unlinked_parent,
)


# Ark. Code § 9-11-102(a) let a female marry at 16 until Act 849 of 2019 raised it to 17:
# https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2019R%2FPublic%2FACT849.pdf
YOUNGEST_SPOUSE_AGE = 16


def receives_ssi(person, period):
    return person("receives_ssi", period) | (person("ssi", period) > 0)


def under_age_limit(person, period, age_limit):
    age = person("age_in_month", period)
    return (age >= 0) & (age < age_limit)


def count_in_shared_units(person, mask):
    """Count the flagged people who share each person's tax unit and SPM unit."""
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    key = tax_unit.astype(np.int64) * (spm_unit.max(initial=0) + 1) + spm_unit
    _, group = np.unique(key, return_inverse=True)
    return np.bincount(group, weights=mask)[group]


def files_a_return(person, period, couple):
    """Tax filers, and those a return with only minors leaves unmarked.

    The model never infers that a minor heads a return. Without a head, the
    oldest person who isn't marked as the spouse files. So does the other half
    of a filer's couple on the same return.
    """
    year = period.this_year
    age = person("age_in_month", period)
    other = ~person("is_tax_unit_spouse", year)
    oldest = other & (age == person.tax_unit.max(np.where(other, age, -np.inf)))
    files = person("is_tax_unit_head_or_spouse", year) | (
        without_head(person, year) & oldest
    )
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    same_return = person.marital_unit.min(tax_unit) == person.marital_unit.max(tax_unit)
    return files | (couple & same_return & person.marital_unit.any(files))


def without_head(person, year):
    return ~person.tax_unit.any(person("is_tax_unit_head", year))


def in_couple(person, period):
    """Members of a two-person marital unit who aren't a parent and child.

    Ids can show that. So can ages: somebody who is too young to marry and at most
    half as old as the other member is a child, not a spouse.
    """
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    linked = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        linked |= (parent >= 0) & (marital_unit[parent] == marital_unit)
    age = person("age_in_month", period)
    younger = person.marital_unit.min(age)
    child = (younger < YOUNGEST_SPOUSE_AGE) & (
        2 * younger <= person.marital_unit.max(age)
    )
    pair = person.marital_unit.nb_persons() == 2
    return pair & ~child & ~person.marital_unit.any(linked)


def married_filer(person, period):
    """Tax filers whose marriage shows, whatever their age.

    A couple shows in a two-person marital unit or as a return with a marked
    spouse, and both halves count. Only a married person files separately. The
    federal parameters behind filing status are complete from 2015.
    """
    year = period.this_year
    couple = in_couple(person, period)
    files = files_a_return(person, period, couple)
    married = couple | person.tax_unit.any(person("is_tax_unit_spouse", year))
    if period.start.year >= 2015:
        status = person.tax_unit("filing_status", year)
        married = married | (status == status.possible_values.SEPARATE)
    return files & married


def adult_filer(person, period, age_limit):
    """Tax filers who are adults, or minors who are married or approved heads."""
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    adult = filer & (person("age_in_month", period) >= age_limit)
    approved = person("ar_tea_minor_parent_is_head", period)
    minor_head = approved & (filer | without_head(person, year))
    return adult | minor_head | married_filer(person, period)


def minor_applicant(person, period):
    """The parent in an application for a minor parent and her child only.

    She is the oldest person entered in it.
    """
    applies = person("ar_tea_in_minor_parent_application", period)
    age = person("age_in_month", period)
    return applies & (age == person.spm_unit.max(np.where(applies, age, -np.inf)))


def outside_minor_parent_application(person, period):
    """People left out of an application for a minor parent and her child only."""
    applies = person("ar_tea_in_minor_parent_application", period)
    return person.spm_unit.any(applies) & ~applies


def lives_with_linked_parent(person, period):
    first, second = co_resident_parent_indices(person, period)
    return (first >= 0) | (second >= 0)


def parents_live_elsewhere(person, period):
    year = period.this_year
    both_named = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    return both_named & ~lives_with_linked_parent(person, period)


def has_child_not_shown(person, period):
    """Whether someone has own children that neither ids nor their return shows.

    A return shows a child as a related dependent younger than its filers.
    """
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    age = person("age_in_month", period)
    youngest_filer_age = person.tax_unit.min(np.where(filer, age, np.inf))
    shown = (
        ~filer
        & ~has_parent_ids(person, year)
        & person("is_related_to_head_or_spouse", year)
        & (age < youngest_filer_age)
    )
    others = count_in_shared_units(person, shown) - shown
    return unlinked_parent(person, year) & (
        person("own_children_in_household", year) > others
    )


def has_one_parent_id(person, year):
    return (person("parent_1_id", year) != 0) ^ (person("parent_2_id", year) != 0)


def shares_parent_id(person, year, other):
    """Whether each person and the one in row ``other`` have a parent id in common."""
    shared = np.zeros(person.count, dtype=bool)
    ids = [person("parent_1_id", year), person("parent_2_id", year)]
    for own in ids:
        for theirs in ids:
            shared |= (own != 0) & (theirs[other] == own)
    return shared


def shown_as_other_kin(person, period, child):
    """Whether ids show each person as a child's relative who isn't the parent.

    ``child`` is the row of someone with one parent id. A person who shares that id
    is a brother or sister. A person whom the named parent's ids name is a
    grandparent. A person who shares a parent id with the named parent is an aunt
    or uncle.
    """
    year = period.this_year
    row = np.arange(person.count)
    first, second = co_resident_parent_indices(person, period)
    named = np.maximum(first, second)[child]
    grandparent = (first[named] == row) | (second[named] == row)
    return shares_parent_id(person, year, child) | (
        (named >= 0) & (grandparent | shares_parent_id(person, year, named))
    )


def unclear_support(person, period, p):
    """Child support of an adult on SSI that may be for a child outside the case.

    That child is under the age limit and can't join because of SSI or immigration
    status. Ids name the adult, or they leave a parent out and the adult has more own
    children than ids show.
    """
    year = period.this_year
    row = np.arange(person.count)
    age = person("age_in_month", period)
    minor = under_age_limit(person, period, p.child_age_limit)
    on_ssi = receives_ssi(person, period)
    support = np.where(
        on_ssi & ~minor, np.maximum(person("child_support_received", period), 0), 0
    )
    if not support.any():
        return support
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    cannot_join = minor & (
        on_ssi | ~person("ar_tea_immigration_status_eligible", period)
    )
    first, second = co_resident_parent_indices(person, period)
    leaves_out_parent = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    linked = linked_child_count(person, year)
    has_more = (linked == 0) | (person("own_children_in_household", year) > linked)
    child_outside = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        named = (first[member] == row) | (second[member] == row)
        possible = (
            has_more
            & leaves_out_parent[member]
            & (age - age[member] >= p.parent_child_age_difference)
        )
        child_outside |= (
            (member >= 0)
            & cannot_join[member]
            & (spm_unit[member] == spm_unit)
            & (named | possible)
        )
    return np.where(child_outside, support, 0)


def children_of_other_parent(person, period, p):
    """Find the children whose one parent id leaves out a parent in the home.

    For each position in the household, yield the row of the member there and
    whether each person is the parent whom that member's one id leaves out.

    A person's reported own children are matched one by one with the people who can be
    them. First come everybody whose id names the person and, among younger people,
    the ones without ids, the adults with one id, and the minors with one id who can't
    be in the case because of SSI or their immigration status. A stepchild can be only
    a little younger, so no age difference rules them out. Next come the other minors
    with one id on the person's return. Only an own child left over after those is such
    a minor elsewhere in the home. A child of the person's own in this step or the last
    is at least p.parent_child_age_difference years younger.

    That keeps out a grandparent or a stepparent whose own child is the child's parent,
    and a grown sister whose own child gets SSI. It also keeps out a second parent who
    is older than the child's linked parent, because the entries are the same. Two ids
    on the linked parent or on the child settle it.

    Unclear support for the linked parent can decide whether the family with the second
    parent gets a grant. Then the second parent stays out until the support is entered on
    each child.
    """
    year = period.this_year
    row = np.arange(person.count)
    age = person("age_in_month", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, period)
    named_parent = np.maximum(first, second)
    # Two people whom one child's ids name are its parents, not parent and child.
    both = (first >= 0) & (second >= 0)
    co_parent = np.full(person.count, -1)
    co_parent[first[both]] = second[both]
    co_parent[second[both]] = first[both]
    # A minor with one id is a child to match, even if she is a parent herself. One
    # id doesn't say who the other parent is, so an adult with one id can be the own
    # child or stepchild of anybody who is older.
    minor = under_age_limit(person, period, p.child_age_limit)
    minor_with_one_id = minor & has_one_parent_id(person, year)
    can_join = person("ar_tea_immigration_status_eligible", period) & ~receives_ssi(
        person, period
    )
    matched_first = ~has_parent_ids(person, year) | (
        has_one_parent_id(person, year) & ~minor
    )

    def can_be_own_child(member):
        return (
            (member >= 0)
            & (named_parent[member] != row)
            & (co_parent != member)
            & (age > age[member])
            & ~shares_parent_id(person, year, member)
        )

    def possible_minor(member):
        return (
            can_be_own_child(member)
            & minor_with_one_id[member]
            & ~shown_as_other_kin(person, period, member)
        )

    def left_out_by(member):
        old_enough = age - age[member] >= p.parent_child_age_difference
        return possible_minor(member) & old_enough

    # The first count has everybody whose id names the person.
    others = linked_child_count(person, year)
    on_return = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        others = others + (can_be_own_child(member) & matched_first[member])
        others = others + (possible_minor(member) & ~can_join[member])
        on_return = on_return + (
            left_out_by(member) & can_join[member] & (tax_unit[member] == tax_unit)
        )
    left_over = np.where(
        has_child_not_shown(person, period)
        & ~person("ar_tea_other_parent_is_unclear", period),
        person("own_children_in_household", year) - others,
        0,
    )
    for member in household_member_indices(person):
        before = np.where(tax_unit[member] == tax_unit, 0, on_return)
        yield (
            member,
            left_out_by(member)
            & can_join[member]
            & (spm_unit[member] == spm_unit)
            & (left_over > before),
        )


def may_be_unshown_parent(person, period, p):
    """People outside the case who may be a parent of a child or minor parent in it.

    One of the child's parent ids is left out, and the person is at least
    p.parent_child_age_difference years older and could join the case. Ids that show
    another relative rule them out. So does a count of own children that ids fill.
    """
    year = period.this_year
    row = np.arange(person.count)
    age = person("age_in_month", period)
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    child = person("ar_tea_qualifying_child", period) | (
        person("ar_tea_unit_member", period)
        & under_age_limit(person, period, p.child_age_limit)
    )
    first, second = co_resident_parent_indices(person, period)
    leaves_out_parent = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    own_children = person("own_children_in_household", year)
    all_named = (own_children > 0) & (own_children <= linked_child_count(person, year))
    outside = (
        ~person("ar_tea_income_and_resources_count", period)
        & person("ar_tea_immigration_status_eligible", period)
        & ~receives_ssi(person, period)
        & ~outside_minor_parent_application(person, period)
    )
    may_be = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        may_be |= (
            (member >= 0)
            & child[member]
            & leaves_out_parent[member]
            & (spm_unit[member] == spm_unit)
            & (first[member] != row)
            & (second[member] != row)
            & (age - age[member] >= p.parent_child_age_difference)
            & ~shown_as_other_kin(person, period, member)
        )
    return may_be & outside & ~all_named


def lives_with_parent_or_relative(person, period, p):
    year = period.this_year
    without_ids = ~has_parent_ids(person, year)
    # A person is never their own caretaker, so each count leaves them out.
    filer = adult_filer(person, period, p.child_age_limit)
    on_return = filer | (unlinked_parent(person, year) & without_ids)
    with_relative = (
        ~person("is_tax_unit_head_or_spouse", year)
        & ~filer
        & person("is_related_to_head_or_spouse", year)
        & (count_in_shared_units(person, on_return) > on_return)
    )
    # The relationship flag is about the return, so a parent who isn't on it
    # counts whatever the flag says.
    parent = has_child_not_shown(person, period)
    with_parent = without_ids & (person.spm_unit.sum(parent) > parent)
    with_other_parent = np.zeros(person.count, dtype=bool)
    for member, is_parent in children_of_other_parent(person, period, p):
        with_other_parent[member[is_parent]] = True
    # An application for a minor parent and her child says whose child it is.
    applies = person("ar_tea_in_minor_parent_application", period)
    in_application = applies & ~minor_applicant(person, period)
    return (
        lives_with_linked_parent(person, period)
        | with_relative
        | with_parent
        | with_other_parent
        | in_application
    )


def linked_to_filer(person, period, filer):
    """Whether ids make a person the parent or child of a filer on their return."""
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    linked = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        same_return = (
            (parent >= 0) & (tax_unit[parent] == tax_unit) & filer & filer[parent]
        )
        linked |= same_return
        linked[parent[same_return]] = True
    return linked


def parent_or_stepparent(person, period, p):
    """Parents and stepparents of a qualifying child."""
    year = period.this_year
    age_limit = p.child_age_limit
    child = person("ar_tea_qualifying_child", period)
    filer = person("is_tax_unit_head_or_spouse", year)
    without_ids = child & ~has_parent_ids(person, year)
    other_parent = np.zeros(person.count, dtype=bool)
    for member, is_parent in children_of_other_parent(person, period, p):
        other_parent |= is_parent & child[member]
    presumed_children = (
        child
        & person("is_related_to_head_or_spouse", year)
        & ~lives_with_linked_parent(person, period)
        & ~parents_live_elsewhere(person, period)
    )
    # Ids can show that an adult on the return is another filer's child. If they
    # report no child and are less than p.parent_child_age_difference years older
    # than the youngest one, they are a grown sibling. Otherwise they may be a
    # young parent.
    age = person("age_in_month", period)
    youngest = person.tax_unit.min(np.where(presumed_children, age, np.inf))
    grown_sibling = (
        linked_to_filer(person, period, filer)
        & ~person("is_parent", year)
        & (age - youngest < p.parent_child_age_difference)
    )
    parent = (
        is_parent_of_any(person, year, child)
        | (
            has_child_not_shown(person, period)
            & (person.spm_unit.sum(without_ids) > without_ids)
        )
        | other_parent
        | (
            adult_filer(person, period, age_limit)
            & ~grown_sibling
            & (count_in_shared_units(person, presumed_children) > 0)
        )
        | (
            minor_applicant(person, period)
            & person.spm_unit.any(child & ~minor_applicant(person, period))
        )
    )
    # The model can pair a parent with their own parent or grown child on a
    # return. Ids that link the two show they are not a couple.
    spouse = (
        person.marital_unit.any(parent) | (filer & person.tax_unit.any(parent & filer))
    ) & ~linked_to_filer(person, period, filer)
    return parent | spouse


def may_be_grown_sibling(person, period, p):
    """People counted as a child's parent who may be the child's grown sibling.

    Ids make them the child of another filer on the return. The child has no ids, and
    they are at least p.parent_child_age_difference years older and report no child.
    """
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    without_ids = person("ar_tea_qualifying_child", period) & ~has_parent_ids(
        person, year
    )
    age = person("age_in_month", period)
    youngest = person.tax_unit.min(np.where(without_ids, age, np.inf))
    return (
        linked_to_filer(person, period, filer)
        & ~person("is_parent", year)
        & (age - youngest >= p.parent_child_age_difference)
    )


def support_through_ssi_parent(person, period, support, p):
    """Each child's part of the child support that an adult parent on SSI receives.

    The support is for that parent's children under the age limit. They are the ones
    whose ids name the parent and, if the parent has more, the ones whose ids leave a
    parent out. The parent's own return comes first. If nothing shows a child of the
    parent's own, it is for every child in the SPM unit.

    When they are all in the case, the support counts once, in equal parts. When one
    of them isn't, for example because of SSI, nothing shows whose support it is. Then
    it doesn't count until it is entered on each child.
    """
    year = period.this_year
    row = np.arange(person.count)
    age = person("age_in_month", period)
    minor = under_age_limit(person, period, p.child_age_limit)
    receives = (
        receives_ssi(person, period)
        & ~minor
        & parent_or_stepparent(person, period, p)
        & ~outside_minor_parent_application(person, period)
    )
    support = np.where(receives, np.maximum(support, 0), 0)
    parts = np.zeros(person.count)
    if not support.any():
        return parts
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, period)
    leaves_out_parent = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    own_children = person("own_children_in_household", year)
    linked = linked_child_count(person, year)
    has_more = (linked == 0) | (own_children > linked)
    child = minor | person("ar_tea_qualifying_child", period)

    def possible_children(member):
        """The children shown as the parent's, the other possible ones, and all."""
        in_unit = (member >= 0) & child[member] & (spm_unit[member] == spm_unit)
        named = in_unit & ((first[member] == row) | (second[member] == row))
        possible = (
            in_unit
            & ~named
            & has_more
            & leaves_out_parent[member]
            & (age - age[member] >= p.parent_child_age_difference)
        )
        on_return = possible & (tax_unit[member] == tax_unit)
        return np.array([named | on_return, possible & ~on_return, in_unit])

    shown, elsewhere, everyone = sum(
        possible_children(member).astype(int)
        for member in household_member_indices(person)
    )
    adds_elsewhere = (shown == 0) | (own_children > shown)
    number = shown + adds_elsewhere * elsewhere

    def can_be_for(member):
        is_shown, is_elsewhere, is_child = possible_children(member)
        return np.where(
            number > 0, is_shown | (adds_elsewhere & is_elsewhere), is_child
        )

    in_case = person("ar_tea_qualifying_child", period)
    for member in household_member_indices(person):
        support = np.where(can_be_for(member) & ~in_case[member], 0, support)
    part = support / np.maximum(np.where(number > 0, number, everyone), 1)
    for member in household_member_indices(person):
        gets_part = can_be_for(member)
        parts += np.bincount(
            member[gets_part], weights=part[gets_part], minlength=person.count
        )
    return parts


def caretaker_relative(person, period, age_limit, can_join):
    """The one nonparent relative who can join: the head, or else the spouse."""
    child = person("ar_tea_qualifying_child", period)
    in_care = child & parents_live_elsewhere(person, period)
    candidate = (
        can_join
        & adult_filer(person, period, age_limit)
        & (count_in_shared_units(person, in_care) > 0)
    )
    head = candidate & person("is_tax_unit_head", period.this_year)
    return head | (candidate & (count_in_shared_units(person, head) == 0))
