from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def lives_with_own_parent(person, period, years_older=0):
    """Whether the entries show an older child who lives with a parent.

    They do when a parent id names somebody in the household, or when the
    person is a dependent on a tax return with a minor child. The filer is
    then taken for the parent of both, if the filer is at least
    ``years_older`` than the person. Without either, nothing tells an older
    child from a parent or partner.
    """
    year = period.this_year
    parent_1, parent_2 = co_resident_parent_indices(person, period)
    age = person("age", year)
    filer_age = person.tax_unit.max(person("is_tax_unit_head", year) * age)
    claimed = (
        person("is_tax_unit_dependent", year)
        & person.tax_unit.any(person("fl_tca_minor_child", period))
        & (filer_age - age >= years_older)
    )
    return (parent_1 >= 0) | (parent_2 >= 0) | claimed
