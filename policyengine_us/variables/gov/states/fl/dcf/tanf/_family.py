import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)

# A person who was younger than this at a child's birth isn't taken for the
# child's parent. No rule sets the number. It is the model's assumption.
YOUNGEST_PARENT_AGE = 13


def has_parent_at_home(person, period):
    """Whether a parent id names somebody in the household."""
    parent_1, parent_2 = co_resident_parent_indices(person, period)
    return (parent_1 >= 0) | (parent_2 >= 0)


def ids_show_sibling(person, period, children):
    """Whether parent ids show that none of ``children`` is the person's own.

    They do when the person has a parent id that names somebody in the household
    and the ids show a relative of each of the children. If a child's ids name
    only somebody else's child, the person can be the other parent.
    """
    return has_parent_at_home(person, period) & ids_show_other_relative(
        person, period, children
    )


def ids_show_other_relative(person, period, children):
    """Whether parent ids show a relative beside a parent of each of ``children``.

    Each child in the SPM unit must have a parent id that names somebody else in
    the household, and that parent must be the person's own child, parent,
    brother or sister. Then the person is the child's grandparent, older brother
    or sister, or aunt or uncle. No child's id may name the person.
    """
    first, second = co_resident_parent_indices(person, period)
    if not np.any((first >= 0) | (second >= 0)):
        return np.zeros(person.count, dtype=bool)
    own_row = np.arange(person.count)

    def parents_of(rows):
        return [np.where(rows >= 0, slot[rows], -1) for slot in (first, second)]

    def named(rows, others):
        return np.any([(a >= 0) & (a == b) for a in rows for b in others], axis=0)

    relative_of_all = person.spm_unit.any(children)
    for child in group_member_indices(person.spm_unit):
        is_child = (child >= 0) & children[child]
        parents = parents_of(child)
        grandparents = [row for parent in parents for row in parents_of(parent)]
        relative = named(grandparents, [own_row]) | named(
            parents + grandparents, [first, second]
        )
        is_own = named(parents, [own_row])
        relative_of_all &= ~is_child | (relative & ~is_own)
    return relative_of_all


def can_be_parent(person, period, children):
    """Whether one of ``children`` can be the person's own, by age and ids."""
    age = person("age", period.this_year)
    youngest = person.spm_unit.min(np.where(children, age, np.inf))
    old_enough = age - youngest >= YOUNGEST_PARENT_AGE
    return old_enough & ~ids_show_sibling(person, period, children)


def lives_with_own_parent(person, period, years_older):
    """Whether the entries show an older child who lives with a parent.

    They do when a parent id names somebody in the household, or when the
    person is a dependent on a tax return with a minor child and the filer is at
    least ``years_older`` than the person. A filer who isn't can be a partner.
    Without either, nothing tells an older child from a parent or partner.
    """
    year = period.this_year
    age = person("age", year)
    filer_age = person.tax_unit.max(person("is_tax_unit_head", year) * age)
    claimed = (
        person("is_tax_unit_dependent", year)
        & person.tax_unit.any(person("fl_tca_minor_child", period))
        & (filer_age - age >= years_older)
    )
    return has_parent_at_home(person, period) | claimed


def entries_fit_other_families(
    person, period, minor_child, student, receives_ssi, leaves, income
):
    """Whether the entries also fit a family that ``leaves`` is wrong for.

    ``student`` is a full-time high school student of 19, and ``leaves`` are the
    people whom the entries seem to show outside the group. The entries fit more
    than one family in four cases:

    - Child support is entered on somebody who can receive it for others, and it
      can be for a child who stays and for a child who leaves. A grown parent who
      lives with a parent of their own can be such a child, and so can a grown
      child of the person who has the entry.
    - An adult who stays may be neither a parent nor the only caretaker, and the
      adult or somebody who leaves has income, or the adult is pregnant.
    - The only adult, apart from grown children, receives SSI and has a benefit
      that can be for a minor child.
    - The minor children can belong to two families, and the model has one group
      for an SPM unit.
    """
    year = period.this_year
    spm_unit = person.spm_unit
    age = person("age", year)
    is_parent = person("is_parent", year)
    stays = ~leaves
    legal = person("is_citizen_or_legal_immigrant", year)
    named = linked_child_count(person, period, minor_child) > 0
    can_have_child = can_be_parent(person, period, minor_child)

    # Support. A student of 19 who stays can be a child or a parent.
    support = person("child_support_received", year) > 0
    child = (minor_child | student) & ~person("fl_tca_is_payee", period)
    child_stays = child & stays
    child_leaves = child & (leaves | ~minor_child)
    grown_child = leaves & ~minor_child & ~student
    grown_child &= spm_unit.max(age) - age >= YOUNGEST_PARENT_AGE
    own_support = ~is_parent & np.where(
        minor_child, ~can_have_child, ids_show_sibling(person, period, minor_child)
    )
    # Support past 18 can be for a grown parent (section 743.07(2)), and for that
    # parent's own child, whoever receives it. Another parent whom a minor child's
    # id names isn't the grown parent's own parent.
    oldest_other = spm_unit.max(np.where(named, -np.inf, age))
    grown_parent = ~minor_child & is_parent
    grown_parent &= has_parent_at_home(person, period) | (
        oldest_other - age >= YOUNGEST_PARENT_AGE
    )
    parent_stays = grown_parent & stays
    for_one_who_stays = (
        (spm_unit.sum(child_stays) > child_stays)
        | (child_stays & ~is_parent)
        | (spm_unit.sum(parent_stays) > parent_stays)
    )
    # Support on a parent can be for a grown child whom parent ids show.
    sibling_leaves = leaves & ~minor_child & ~student & ~receives_ssi
    for_one_who_leaves = (
        (spm_unit.sum(child_leaves) > child_leaves)
        | ((child_leaves | grown_child) & ~is_parent)
        | spm_unit.any(grown_parent & receives_ssi)
        | (linked_child_count(person, period, sibling_leaves) > 0)
    )
    unclear_support = support & ~own_support & for_one_who_stays & for_one_who_leaves

    # Adults. A child count can mean a grown child if one lives in the home.
    # Two adults of similar age on one tax return are taken for the parents if
    # nobody is marked.
    adult = ~minor_child & (stays | receives_ssi)
    youngest = spm_unit.min(np.where(adult, age, np.inf))
    counts_minors = is_parent & (age - youngest < YOUNGEST_PARENT_AGE)
    # The model never pairs a full-time student by default (see fl_tca_minor_child).
    married = (person.marital_unit.nb_persons() == 2) & person(
        "is_full_time_student", year
    )
    possible = adult & (can_have_child | named) & ~married
    oldest_possible = spm_unit.max(np.where(possible, age, -np.inf))
    youngest_possible = spm_unit.min(np.where(possible, age, np.inf))
    similar_age = (oldest_possible - age < YOUNGEST_PARENT_AGE) & (
        age - youngest_possible < YOUNGEST_PARENT_AGE
    )
    nobody_marked = ~spm_unit.any(adult & is_parent)
    one_return = person.tax_unit.sum(possible) == spm_unit.sum(possible)
    taken_for_parent = possible & (
        (spm_unit.sum(possible) == 1) | (nobody_marked & similar_age & one_return)
    )
    shown = named | counts_minors | married | (spm_unit.sum(adult) == 1)
    unclear_adult = adult & stays & ~shown & ~taken_for_parent
    changes_income = spm_unit.any((leaves & (income != 0)) | support)
    unclear = (unclear_adult | (stays & ~legal)) & (
        (income != 0) | changes_income | person("fl_tca_pregnancy_eligible", period)
    )

    # Benefits. They belong to the person they are for (DCF 1820.0903). Social
    # Security for disability or retirement is the adult's own. The model stores
    # amounts in 32 bits, so the difference is rounded.
    benefit = person("survivor_benefits", year) + person("veterans_benefits", year)
    benefit += np.round(
        person("social_security", year)
        - person("social_security_disability", year)
        - person("social_security_retirement", year)
    )
    oldest = spm_unit.max(np.where(minor_child, -np.inf, age))
    same_generation = ~minor_child & (oldest - age < YOUNGEST_PARENT_AGE)
    unclear_benefit = (
        receives_ssi
        & same_generation
        & (spm_unit.sum(same_generation) == 1)
        & (benefit > 0)
    )

    # Families. A minor parent and her child are in one family with her parent.
    first, second = co_resident_parent_indices(person, period)
    minor_parent = ((first >= 0) & minor_child[first]) | (
        (second >= 0) & minor_child[second]
    )
    first_generation = minor_child & ~minor_parent
    children = spm_unit.sum(first_generation)
    linked = spm_unit.max(linked_child_count(person, period, first_generation))
    counted = person("own_children_in_household", year)
    one_family = (linked == children) | spm_unit.any(
        adult & counts_minors & (counted >= children)
    )
    with_parent = spm_unit.sum(first_generation & has_parent_at_home(person, period))
    generations = oldest_possible - youngest_possible >= YOUNGEST_PARENT_AGE
    two_families = (children > 1) & ~one_family & (generations | (with_parent > linked))

    return (
        spm_unit.any(minor_child)
        & spm_unit.any(stays & legal)
        & (spm_unit.any(unclear_support | unclear | unclear_benefit) | two_families)
    )
