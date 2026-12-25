from policyengine_us.model_api import MONTHS_IN_YEAR, max_
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def unborn_children(person, period, parameters):
    birth_month = person("social_security_birth_month", period.this_year)
    birth_year = person("birth_year", period.this_year)
    birth_month_known = (birth_month > 0) & (birth_month <= MONTHS_IN_YEAR)
    before_birth = (birth_year > period.start.year) | (
        birth_month_known
        & (birth_year == period.start.year)
        & (birth_month > period.start.month)
    )
    p = parameters(period).gov.states.ca.cdss.infant_supplement
    return p.pay_from_birth_month & before_birth


def born_child_count(person, period, unborn):
    """Count linked children once, retaining any excess annual count."""
    reported = person("own_children_in_household", period.this_year)
    linked = linked_child_count(person, period.this_year)
    future = linked_child_count(person, period.this_year, unborn)
    # The annual roster may include future births or omit linked children.
    # Only the excess over all links represents additional unlinked children.
    return max_(reported, linked) - future
