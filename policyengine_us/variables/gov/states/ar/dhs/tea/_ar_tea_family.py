"""Who belongs to an Arkansas TEA family, from the relationships a run gives.

A parent id decides who a child's parent is. Without ids, the parents are the
adult head and spouse of the child's tax unit, and anyone in the SPM unit who has more
own children than their ids and their own return show. When one id is left out,
someone who reports an own child whom nothing else shows is the other parent. When
both ids name people who live elsewhere, the head and spouse are caretaker
relatives, not parents.

The model has one TEA unit for each SPM unit. 20 CAR § 502-402(f)(3)(A) keeps
"otherwise separate families" apart. Where the entries show two of them, the rules
that find more parents would count one family's income against the other. So those
rules are off there: see ``has_two_families``.
"""

import numpy as np

from policyengine_us.tools.general import has_input_for_period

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


def excluded_for_long_custody(person, period, p):
    """Two consecutive full months in jail establish an absence over 45 days.

    Exclude the person only if a parent, stepparent or caretaker remains at
    home, including someone on SSI. Keep the usual rules for shared homes
    with another TEA family.
    """

    def in_jail_all_month(month):
        return person("is_incarcerated", month) & person(
            "ssi_in_public_institution_full_month", month
        )

    current = in_jail_all_month(period)
    if not current.any():
        return current
    away = current & (
        in_jail_all_month(period.last_month) | in_jail_all_month(period.offset(1))
    )
    # 20 CAR § 502-909(a)(2): a family on TEA keeps the grant for the month in which
    # somebody leaves. In January a blank December doesn't show when that was.
    if period.start.month > 1 or has_input_for_period(
        person.simulation, "is_incarcerated", period.last_month
    ):
        # Another family's enrollment entry makes a blank read as false.
        on_tea = person.spm_unit("is_tanf_enrolled", period) | person.spm_unit(
            "receives_tanf", period
        )
        away = away & (person("is_incarcerated", period.last_month) | ~on_tea)
    if not away.any():
        return away
    caretaker = parent_or_stepparent(person, period, p) | caretaker_candidates(
        person, period, p.child_age_limit, can_join=True
    )
    return (
        away
        & person.spm_unit.any(caretaker & ~away)
        & ~has_other_family(person, period)
    )


def under_age_limit(person, period, age_limit):
    age = person("age_in_month", period)
    return (age >= 0) & (age < age_limit)


def of_child_age(person, period, p):
    """Under the age limit, or in the month of that birthday in a family on TEA."""
    turns_age_limit = (
        person.spm_unit("is_tanf_enrolled", period)
        & (person("age_in_month", period) >= p.child_age_limit)
        & under_age_limit(person, period.last_month, p.child_age_limit)
    )
    return under_age_limit(person, period, p.child_age_limit) | turns_age_limit


def meets_status_test(person, period):
    """The citizenship and immigration test, by the month's list.

    With two families in the home, January's list counts all year. Somebody who joins
    during the year would bring income that counts against the other family.
    """
    status = person("ar_tea_immigration_status_eligible", period)
    other_family = has_other_family(person, period)
    if not other_family.any():
        return status
    january = period.this_year.first_month
    in_january = person("ar_tea_immigration_status_eligible", january)
    return np.where(other_family, in_january, status)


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


def has_other_family(person, period):
    return person.spm_unit("ar_tea_has_other_family", period.this_year)


def in_couple(person, period):
    return couple_by_ids_and_ages(
        person, period, ages_count=~has_other_family(person, period)
    )


def couple_by_ids_and_ages(person, period, ages_count=True):
    """Members of a two-person marital unit who aren't a parent and child.

    Ids can show that. So can ages, where ``ages_count``: somebody who is too young to
    marry and at most half as old as the other member is a child, not a spouse.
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
    return pair & ~(child & ages_count) & ~person.marital_unit.any(linked)


def other_filer(person, period):
    """The row of the other filer on the return, or -1.

    Ids that link the two show a parent and child, not a couple.
    """
    year = period.this_year
    row = np.arange(person.count)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    of_head = person.tax_unit.max(np.where(spouse, row, -1))
    of_spouse = person.tax_unit.max(np.where(head, row, -1))
    other = np.where(head, of_head, np.where(spouse, of_spouse, -1)).astype(int)
    return np.where(linked_to_filer(person, period, head | spouse), -1, other)


def marital_partner(person, period):
    """The row of the other half of a couple's marital unit, or -1."""
    row = np.arange(person.count)
    couple = couple_by_ids_and_ages(person, period)
    return np.where(couple, person.marital_unit.sum(row) - row, -1).astype(int)


def possible_spouses(person, period):
    return marital_partner(person, period), other_filer(person, period)


def paired_by_return_only(person, period):
    """Filers whom only their return pairs with another adult.

    The model marks a second adult on a return as the spouse. That can be a
    dependent of 19 or more, unless an id or is_tax_unit_dependent shows it.
    """
    other = other_filer(person, period)
    return (other >= 0) & (other != marital_partner(person, period))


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


def shown_as_other_kin(person, period, child, spouses):
    """Whether ids show each person as a child's relative who isn't the parent.

    ``child`` is the row of someone who has a free parent id. A person who shares the
    other id is a brother or sister. A person whom the named parent's ids name is a
    grandparent, and so is that person's spouse. A person who shares a parent id with
    the named parent is an aunt or uncle. ``spouses`` comes from ``possible_spouses``.
    """
    year = period.this_year
    row = np.arange(person.count)
    first, second = co_resident_parent_indices(person, period)
    named = np.maximum(first, second)[child]
    grandparent = (first[named] == row) | (second[named] == row)
    for spouse in spouses:
        grandparent |= (spouse >= 0) & (
            (first[named] == spouse) | (second[named] == spouse)
        )
    return shares_parent_id(person, year, child) | (
        (named >= 0) & (grandparent | shares_parent_id(person, year, named))
    )


def support_receivers(person, period, p):
    """Who the child support that a person receives can be for.

    For each position in the household, yield the row of the member there and whether
    each person's support can be for that member.

    Support can go on until the school year after the 19th birthday ends (Ark. Code
    § 9-14-237(a)(1)), so it can be for anybody under p.child_support_age_limit. First
    come the people whose ids name the person, and those on the person's return whose
    ids leave a parent out. The others whose ids leave a parent out come in if the
    first ones are fewer than the person's own children. If the person's own children
    aren't counted, those come in who have no parent in the home by their ids. A count
    that ids fill rules everybody else out, and so do ids that show another relative.

    Somebody on the person's return whose two ids name parents who live elsewhere is in
    the person's care. So is a dependent on SSI with no parent shown in the home.
    Either can receive support even when ids account for all the own children.
    """
    year = period.this_year
    row = np.arange(person.count)
    age = person("age_in_month", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, period)
    leaves_out_parent = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    own_children = person("own_children_in_household", year)
    linked = linked_child_count(person, year)
    all_named = (own_children > 0) & (own_children <= linked)
    without_parent = ~lives_with_linked_parent(person, period)
    parents_elsewhere = parents_live_elsewhere(person, period)
    ssi_dependent = (
        without_parent
        & receives_ssi(person, period)
        & ~person("is_tax_unit_head_or_spouse", year)
    )
    spouses = possible_spouses(person, period)

    def kinds(member):
        young = young_member(person, period, p, member)
        named = young & ((first[member] == row) | (second[member] == row))
        possible = (
            young
            & ~named
            & ~all_named
            & leaves_out_parent[member]
            & (age - age[member] >= p.parent_child_age_difference)
            & ~shown_as_other_kin(person, period, member, spouses)
        )
        on_return = possible & (tax_unit[member] == tax_unit)
        return named | on_return, possible & ~on_return

    shown = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        shown = shown + kinds(member)[0]
    more = (shown == 0) | (own_children > shown)
    for member in household_member_indices(person):
        is_shown, elsewhere = kinds(member)
        comes_in = more | ((own_children == 0) & without_parent[member])
        in_care = (
            young_member(person, period, p, member)
            & (parents_elsewhere[member] | ssi_dependent[member])
            & (tax_unit[member] == tax_unit)
        )
        yield member, is_shown | in_care | (elsewhere & comes_in)


def young_member(person, period, p, member):
    """Whether ``member`` is somebody else in the SPM unit whom support can be for."""
    row = np.arange(person.count)
    young = under_age_limit(person, period, p.child_support_age_limit)
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    in_unit = (member >= 0) & (member != row) & (spm_unit[member] == spm_unit)
    return in_unit & young[member]


def unclear_support(person, period, p):
    """Child support that is entered on an adult and doesn't count because of that.

    The adult gets SSI, and the support may be for somebody outside the case. That is a
    child who can't join because of SSI or immigration status, or somebody of 18 or 19.
    Or the adult has a protected Medicaid status, which leaves out the whole entry.
    """
    minor = under_age_limit(person, period, p.child_age_limit)
    on_ssi = receives_ssi(person, period)
    protected = person("ar_tea_has_protected_ssi_medicaid", period) & ~on_ssi
    support = np.where(
        (on_ssi | protected) & ~minor,
        np.maximum(person("child_support_received", period), 0),
        0,
    )
    if not support.any():
        return support
    cannot_join = (
        ~of_child_age(person, period, p)
        | on_ssi
        | ~person("ar_tea_immigration_status_eligible", period)
    )
    outside = protected.copy()
    for member, can_be_for in support_receivers(person, period, p):
        outside |= can_be_for & cannot_join[member]
    return np.where(outside, support, 0)


def children_of_other_parent(person, period, p):
    """The matches of ``match_other_parents`` that show a parent of a child in the case.

    If the count isn't large enough for every such child, and the ones it counts can all
    be outside the case, nothing shows that the person is a parent of a child in it. Nor
    does anything in a home with another family.
    """
    other_family = has_other_family(person, period)
    child = person("ar_tea_qualifying_child", period)
    # A minor parent is in the case too.
    in_case = child | is_parent_of_any(person, period.this_year, child)
    matches = list(match_other_parents(person, period, p))
    outside = np.zeros(person.count, dtype=int)
    for member, is_parent, _, _ in matches:
        outside = outside + (is_parent & ~in_case[member])
    for member, is_parent, for_every_child, left_over in matches:
        shown = for_every_child | (left_over > outside)
        yield member, is_parent & shown & ~other_family


def match_other_parents(person, period, p):
    """Find the children whose one parent id leaves out a parent in the home.

    For each position in the household, yield the row of the member there, whether each
    person is the parent whom that member's one id leaves out, and whether the person's
    count of own children is large enough for every such child.

    A person's reported own children are matched one by one with the people who can be
    them. First come everybody whose id names the person or the person's spouse and,
    among younger people, the ones whose ids name nobody in the home, the adults with
    one id, and the minors with one id who can't be in the case because of SSI or their
    immigration status. An adult named as a parent who has no parent ids of their
    own must be at least p.parent_child_age_difference years younger to count
    here. Next come the other minors with one id on the person's return. Only
    an own child left over after those is such a minor elsewhere in the home. A child of
    the person's own in this step or the last is at least
    p.parent_child_age_difference years younger.

    That keeps out a grandparent or a stepparent whose own child is the child's parent,
    and a grown sister whose own child gets SSI. A second parent less
    than p.parent_child_age_difference years older than the linked parent can
    still join if the linked parent has no parent ids. A stepparent of that
    adult can look the same. The child's second id settles it.

    Nobody joins this way whom only a return pairs with another adult, or whose child
    is on such a return. The model would count that adult as the spouse. Nor does
    somebody who lives with a spouse other than the child's linked parent.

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
    spouses = possible_spouses(person, period)
    # Two people whom one child's ids name are its parents, not parent and child.
    both = (first >= 0) & (second >= 0)
    co_parent = np.full(person.count, -1)
    co_parent[first[both]] = second[both]
    co_parent[second[both]] = first[both]
    # A minor with one id is a child to match, even if she is a parent herself. One
    # id doesn't say who the other parent is, so an adult with one id can be the own
    # child or stepchild of anybody who is older. So can somebody whose two ids name
    # parents elsewhere, as a stepchild. If she is a parent herself, she can be one of
    # somebody who isn't older too.
    minor = under_age_limit(person, period, p.child_age_limit)
    minor_with_one_id = minor & has_one_parent_id(person, year)
    can_join = person("ar_tea_immigration_status_eligible", period) & ~receives_ssi(
        person, period
    )
    # Only such a child can have a parent to match. Most data name no parents at all.
    if not (minor_with_one_id & can_join).any():
        return
    elsewhere = parents_live_elsewhere(person, period)
    matched_first = (
        ~has_parent_ids(person, year)
        | elsewhere
        | (has_one_parent_id(person, year) & ~minor)
    )
    linked = linked_child_count(person, year)
    linked_adult = ~minor & ~has_parent_ids(person, year) & (linked > 0)
    any_age = elsewhere & (linked > 0)

    def is_named_by(member, other):
        return (
            (member >= 0)
            & (other >= 0)
            & ((first[member] == other) | (second[member] == other))
        )

    def shown_by_spouse(member):
        of_spouse = np.zeros(person.count, dtype=bool)
        for spouse in spouses:
            of_spouse |= is_named_by(member, spouse)
        return of_spouse & ~is_named_by(member, row)

    def can_be_own_child(member):
        gap = age - age[member]
        younger = np.where(
            linked_adult[member], gap >= p.parent_child_age_difference, gap > 0
        )
        return (
            (member >= 0)
            & ~is_named_by(member, row)
            & ~shown_by_spouse(member)
            & (co_parent != member)
            & (younger | (any_age[member] & (member != row)))
            & ~shares_parent_id(person, year, member)
        )

    def possible_minor(member):
        return (
            can_be_own_child(member)
            & minor_with_one_id[member]
            & ~shown_as_other_kin(person, period, member, spouses)
        )

    def left_out_by(member):
        old_enough = age - age[member] >= p.parent_child_age_difference
        return possible_minor(member) & old_enough

    # The first count has everybody whose id names the person.
    others = linked
    on_return = np.zeros(person.count, dtype=int)
    in_unit = np.zeros(person.count, dtype=int)
    unclear_return = person.tax_unit.any(paired_by_return_only(person, period))
    for member in household_member_indices(person):
        others = others + shown_by_spouse(member)
        in_unit = in_unit + (
            left_out_by(member) & can_join[member] & (spm_unit[member] == spm_unit)
        )
        others = others + (can_be_own_child(member) & matched_first[member])
        others = others + (possible_minor(member) & ~can_join[member])
        on_return = on_return + (
            left_out_by(member) & can_join[member] & (tax_unit[member] == tax_unit)
        )
    left_over = np.where(
        has_child_not_shown(person, period)
        & ~unclear_return
        & ~person("ar_tea_other_parent_is_unclear", period),
        person("own_children_in_household", year) - others,
        0,
    )
    for_every_child = left_over >= in_unit
    named_parent = np.maximum(first, second)
    partner = spouses[0]
    for member in household_member_indices(person):
        before = np.where(tax_unit[member] == tax_unit, 0, on_return)
        of_another = (
            (partner >= 0)
            & (named_parent[member] >= 0)
            & (named_parent[member] != partner)
        )
        yield (
            member,
            left_out_by(member)
            & can_join[member]
            & ~unclear_return[member]
            & ~of_another
            & (spm_unit[member] == spm_unit)
            & (left_over > before),
            for_every_child,
            left_over,
        )


def has_two_families(person, period, p):
    """Whether children who can be in the case belong to separate families.

    20 CAR § 502-402(f)(3) keeps families in one house apart, "even if some of the
    children may be half-siblings". A married couple and the children of both are one
    family. So are the children of one parent or caretaker.

    A child's family is the parents whom its ids or ``match_other_parents`` show. If
    they show nobody, it is whoever on the child's return reports a child that no id
    names, or else the filers of the return, or else such a person elsewhere in the
    home. A filer whose ids fill the count of own children comes last. A child whose
    filers are all less than p.parent_child_age_difference years older is a family of
    its own. If nothing places some children, and somebody reports fewer than those and
    isn't on the return of all of them or isn't the only one who reports, they are two
    families too. The result covers the whole SPM unit.

    One more home counts as two families: a child qualifies only later in the year, its
    ids name nobody in the home while another child's do, and an adult off the return
    can be the parent whom they leave out. Then that child stays out all year.
    """
    year = period.this_year
    row = np.arange(person.count)
    child = (
        of_child_age(person, period, p)
        & person("ar_tea_immigration_status_eligible", period)
        & ~receives_ssi(person, period)
        & ~outside_minor_parent_application(person, period)
    )
    child = child & (person.spm_unit.sum(child) > 1)
    if not child.any():
        return child
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    age = person("age_in_month", period)
    both_ids = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    has_parent = np.zeros(person.count, dtype=bool)
    children, parents = [], []

    def add_family(child_row, parent_row):
        children.append(child_row)
        parents.append(parent_row)
        has_parent[child_row] = True

    for parent in co_resident_parent_indices(person, period):
        shown = child & (parent >= 0) & (spm_unit[parent] == spm_unit)
        add_family(row[shown], parent[shown])
    linked = has_parent.copy()
    for member, is_parent, for_every_child, _ in match_other_parents(person, period, p):
        # One of several children with a parent in the home: nothing shows which one.
        shown = is_parent & child[member] & (for_every_child | ~linked[member])
        add_family(member[shown], row[shown])

    partner = marital_partner(person, period)
    own_children = person("own_children_in_household", year)
    not_named = np.where(
        unlinked_parent(person, year),
        np.maximum(own_children - linked_child_count(person, year), 0),
        0,
    )
    reports = not_named > 0
    unplaced = person.spm_unit.sum(child & ~has_parent)
    counted_once = reports & ~((partner >= 0) & reports[partner] & (partner < row))
    of_others = unplaced - person.tax_unit.sum(child & ~has_parent)
    two_reports = person.spm_unit.any(
        reports
        & (not_named < unplaced)
        & ((person.spm_unit.sum(counted_once) > 1) | (of_others > 0))
    )

    files = files_a_return(person, period, couple_by_ids_and_ages(person, period))
    filled = (own_children > 0) & (not_named == 0)
    for is_presumed, on_return in (
        (reports, True),
        (files & ~filled, True),
        (reports, False),
        (files, True),
    ):
        alone = child & ~has_parent
        for member in household_member_indices(person):
            old_enough = age - age[member] >= p.parent_child_age_difference
            shown = (
                (member >= 0)
                & (member != row)
                & alone[member]
                & (spm_unit[member] == spm_unit)
                & is_presumed
                & (old_enough | both_ids[member])
                & ((tax_unit[member] == tax_unit) | (not on_return))
            )
            add_family(member[shown], row[shown])
    # These children are on the return of somebody who is too young to be the parent.
    too_young = child & ~has_parent & person.tax_unit.any(files & ~child)
    add_family(row[too_young], row[too_young])
    married = (partner >= 0) & (spm_unit[partner] == spm_unit)
    one = np.concatenate([*children, row[married]])
    other = np.concatenate([*parents, partner[married]])
    # Give everybody in a family the lowest row in it.
    family = row
    while True:
        lowest = np.minimum(family[one], family[other])
        joined = family.copy()
        np.minimum.at(joined, one, lowest)
        np.minimum.at(joined, other, lowest)
        if (joined == family).all():
            break
        family = joined
    has_family = child & has_parent
    low = person.spm_unit.min(np.where(has_family, family, np.inf))
    high = person.spm_unit.max(np.where(has_family, family, -np.inf))
    january = person("ar_tea_immigration_status_eligible", year.first_month)
    joins_later = child & ~january & ~linked & (person.spm_unit.sum(linked) > 0)
    other_parent = np.zeros(person.count, dtype=bool)
    if joins_later.any():
        for member, can_be_parent in left_out_parents(person, period, p):
            other_parent |= (
                can_be_parent
                & joins_later[member]
                & (tax_unit[member] != tax_unit)
                & (family[member] != family)
            )
    return two_reports | (high > low) | person.spm_unit.any(other_parent)


def left_out_parents(person, period, p):
    """Who can be the parent whom somebody's ids leave out.

    For each position in the household, yield the row of the member there and whether
    each person can be that parent. The person is at least
    p.parent_child_age_difference years older. Somebody who reports an own child that
    nothing shows only has to be older. Ids that show another relative rule a person
    out. So does a count of own children that ids fill.
    """
    year = period.this_year
    row = np.arange(person.count)
    age = person("age_in_month", period)
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, period)
    leaves_out_parent = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    own_children = person("own_children_in_household", year)
    all_named = (own_children > 0) & (own_children <= linked_child_count(person, year))
    reports_child = has_child_not_shown(person, period)
    spouses = possible_spouses(person, period)
    for member in household_member_indices(person):
        yield (
            member,
            (member >= 0)
            & ~all_named
            & leaves_out_parent[member]
            & (spm_unit[member] == spm_unit)
            & (first[member] != row)
            & (second[member] != row)
            & (
                (age - age[member] >= p.parent_child_age_difference)
                | (reports_child & (age > age[member]))
            )
            & ~shown_as_other_kin(person, period, member, spouses),
        )


def may_be_unshown_parent(person, period, p):
    """People outside the case who may be a parent of a child or minor parent in it.

    They could join the case, and ``left_out_parents`` finds them for the child. A child
    whose second parent ``children_of_other_parent`` shows has no other one.
    """
    child = person("ar_tea_qualifying_child", period) | (
        person("ar_tea_unit_member", period)
        & under_age_limit(person, period, p.child_age_limit)
    )
    for member, is_parent in children_of_other_parent(person, period, p):
        child[member[is_parent]] = False
    outside = (
        ~person("ar_tea_income_and_resources_count", period)
        & ~excluded_for_long_custody(person, period, p)
        & person("ar_tea_immigration_status_eligible", period)
        & ~receives_ssi(person, period)
        & ~outside_minor_parent_application(person, period)
    )
    may_be = np.zeros(person.count, dtype=bool)
    for member, can_be_parent in left_out_parents(person, period, p):
        may_be |= can_be_parent & child[member]
    return may_be & outside


def may_be_unshown_child(person, period, p):
    """People under 18 outside the case who may belong to it as a child.

    They could join the case, but nothing shows who is responsible for them. Mostly they
    file alone. 20 CAR § 502-402(b)(3) puts a brother or sister in the case "for whom the
    parent or other adult caretaker has responsibility", and (f)(3)(B) every child in the
    home for whom the caretaker relative has it. A cousin for whom nobody in the home is
    responsible has the same entries, even if both ids name parents who live elsewhere.
    """
    return (
        person.spm_unit.any(person("ar_tea_qualifying_child", period))
        & under_age_limit(person, period, p.child_age_limit)
        & ~person("ar_tea_income_and_resources_count", period)
        & person("ar_tea_immigration_status_eligible", period)
        & ~receives_ssi(person, period)
        & ~outside_minor_parent_application(person, period)
    )


def waits_for_support(person, period):
    """People who would join as the other parent if unclear support didn't decide."""
    return (
        person("ar_tea_may_be_unshown_parent", period)
        & person("ar_tea_other_parent_is_unclear", period)
        & has_child_not_shown(person, period)
    )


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
    # If the parent reports fewer own children than these, nothing shows which of them are
    # the parent's. Then an id has to settle it.
    other_family = has_other_family(person, period)
    for member, is_parent, for_every_child, _ in match_other_parents(person, period, p):
        placed = is_parent & for_every_child & ~other_family
        with_other_parent[member[placed]] = True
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
        & ~has_other_family(person, period)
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

    The support is for the people in ``support_receivers``. If nothing shows any, it is
    for everybody in the SPM unit who is young enough.

    When they are all in the case, the support counts once, in equal parts. When one
    of them isn't, for example because of SSI or an age of 18 or 19, nothing shows whose
    support it is. Then it doesn't count until it is entered on each child. Nor does it
    count if another family lives in the home.
    """
    minor = under_age_limit(person, period, p.child_age_limit)
    receives = (
        receives_ssi(person, period)
        & ~minor
        & parent_or_stepparent(person, period, p)
        & ~outside_minor_parent_application(person, period)
        & ~has_other_family(person, period)
    )
    support = np.where(receives, np.maximum(support, 0), 0)
    parts = np.zeros(person.count)
    if not support.any():
        return parts
    receivers = list(support_receivers(person, period, p))
    has_receiver = np.zeros(person.count, dtype=bool)
    for _, can_be_for in receivers:
        has_receiver |= can_be_for
    receivers = [
        (
            member,
            np.where(has_receiver, can_be_for, young_member(person, period, p, member)),
        )
        for member, can_be_for in receivers
    ]
    in_case = person("ar_tea_qualifying_child", period)
    number = np.zeros(person.count, dtype=int)
    for member, gets_part in receivers:
        number = number + gets_part
        support = np.where(gets_part & ~in_case[member], 0, support)
    part = support / np.maximum(number, 1)
    for member, gets_part in receivers:
        parts += np.bincount(
            member[gets_part], weights=part[gets_part], minlength=person.count
        )
    return parts


def caretaker_candidates(person, period, age_limit, can_join):
    """The filers of a return with a child in care, who aren't the child's parents."""
    child = person("ar_tea_qualifying_child", period)
    in_care = child & parents_live_elsewhere(person, period)
    return (
        can_join
        & adult_filer(person, period, age_limit)
        & (count_in_shared_units(person, in_care) > 0)
    )


def caretaker_relative(person, period, age_limit, can_join):
    """The one nonparent relative who can join: the head, or else the spouse."""
    candidate = caretaker_candidates(person, period, age_limit, can_join)
    head = candidate & person("is_tax_unit_head", period.this_year)
    return head | (candidate & (count_in_shared_units(person, head) == 0))


def other_caretaker(person, period, p):
    """The caretaker in the case, and the other filer who could join instead.

    Only one of them may join, and they choose (20 CAR § 502-402(b)(4)). Somebody who is
    in the case as a parent or stepparent of another child has no such choice.
    """
    can_join = ~receives_ssi(person, period) & meets_status_test(person, period)
    candidate = (
        caretaker_candidates(person, period, p.child_age_limit, can_join)
        & ~parent_or_stepparent(person, period, p)
        & ~outside_minor_parent_application(person, period)
    )
    joins = candidate & person("ar_tea_unit_member", period)
    return joins, candidate & ~joins & (count_in_shared_units(person, joins) > 0)


def income_in_case(person, period, p, wages_only=False):
    """What each person's income would add to the countable income as a member.

    A child's wages don't count (20 CAR § 502-510(a)(4)). A child's other income does.
    """
    work = p.income.work_deduction
    enrolled = person.spm_unit("is_tanf_enrolled", period)
    kept = (1 - work.expense_rate) * np.where(enrolled, 1 - work.incentive_rate, 1)
    earned = person("tanf_gross_earned_income", period).astype(float) * kept
    minor = under_age_limit(person, period, p.eligibility.child_age_limit)
    wages = np.where(minor, 0, earned)
    if wages_only:
        return wages
    unearned = person("tanf_gross_unearned_income", period).astype(float)
    protected = person("ar_tea_has_protected_ssi_medicaid", period)
    return wages + np.where(protected, 0, np.maximum(unearned, 0))


def keeps_tea_grant(
    spm_unit, period, parameters, savings, change, possible_parent=False
):
    """Whether TEA's limits hold if the unit has these savings and its income changes.

    ``change`` is 1 for a person who joins and -1 for one who leaves. The lists of wages
    and other income start in July 2010. Before that only the savings count.
    """
    p = parameters(period).gov.states.ar.dhs.tea
    # Equal vehicle values give the largest possible countable amount. For a
    # possible parent, use only a supplied value, and only wages because a
    # missing Medicaid protection entry looks the same as a negative answer.
    vehicle_value = "ar_tea_countable_vehicle_value"
    vehicles = 0
    if not possible_parent or any(
        has_input_for_period(spm_unit.simulation, vehicle_value, when)
        for when in (period, period.this_year)
    ):
        vehicles = np.maximum(spm_unit(vehicle_value, period).astype(float), 0)
    keeps = np.round(savings + vehicles, 2) <= p.resources.limit
    if period.start < (2010, 7, 1):
        return keeps
    income = spm_unit("ar_tea_countable_income", period).astype(float) + spm_unit.sum(
        change * income_in_case(spm_unit.members, period, p, wages_only=possible_parent)
    )
    return keeps & (np.round(income, 2) <= p.income.income_limit)
