import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
