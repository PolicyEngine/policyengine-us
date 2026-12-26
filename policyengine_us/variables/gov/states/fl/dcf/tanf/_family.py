import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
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

    They do when the person and each of the children have a parent id that names
    somebody in the household. A child's id that names the person makes the
    person a parent instead (see is_parent).
    """
    has_parent = has_parent_at_home(person, period)
    return has_parent & ~person.spm_unit.any(children & ~has_parent)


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
