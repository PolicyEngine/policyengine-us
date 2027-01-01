from policyengine_us.model_api import MONTHS_IN_YEAR, max_, min_, where
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def own_birth_year(person, year):
    """Core supplies zero for missing years when another person enters one."""
    entered = person("birth_year", year)
    calculated = (year.start.year - person("age", year)).astype(entered.dtype)
    return where(entered > 0, entered, calculated)


def unborn_children(person, period, parameters):
    birth_month = person("social_security_birth_month", period.this_year)
    birth_year = own_birth_year(person, period.this_year)
    birth_month_known = (birth_month > 0) & (birth_month <= MONTHS_IN_YEAR)
    before_birth = (birth_year > period.start.year) | (
        birth_month_known
        & (birth_year == period.start.year)
        & (birth_month > period.start.month)
    )
    p = parameters(period).gov.states.ca.cdss.infant_supplement
    return p.pay_from_birth_month & before_birth


def child_roster(person, period):
    """Include linked children and possible unlinked children, not minor parents."""
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    parent = (person("own_children_in_household", year) > 0) | (
        linked_child_count(person, year) > 0
    )
    child = person("is_child", year) | (
        own_birth_year(person, year) >= period.start.year
    )
    return (first >= 0) | (second >= 0) | (child & ~parent)


def born_child_count(person, period, unborn):
    """Apply MPP 45-200.2 to linked children and any extra reports."""
    reported = person("own_children_in_household", period.this_year)
    linked = linked_child_count(person, period.this_year)
    future = linked_child_count(person, period.this_year, unborn)
    # The annual roster may include future births or omit linked children.
    # Only the excess over all links represents additional unlinked children.
    born = linked - future
    extra = max_(reported - linked, 0)
    if unborn.any():
        roster = child_roster(person, period)
        available = person.household.sum(roster & ~unborn) - born
        # A count larger than the entire roster can include omitted children.
        complete = reported <= person.household.sum(roster)
        extra = where(complete, min_(extra, available), extra)
    return born + extra
