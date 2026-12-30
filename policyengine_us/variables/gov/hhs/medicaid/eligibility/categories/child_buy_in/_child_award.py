"""Dates for an approved Family Opportunity Act case."""

from policyengine_us.model_api import MONTHS_IN_YEAR, has_input_for_period


def award_in_effect(person, period):
    """Return the approval window before the program's age and termination tests."""
    year = period.this_year
    month = period.start.month
    start = person("medicaid_child_buy_in_effective_month", year)
    prior = person("medicaid_child_buy_in_effective_month", year.last_year)
    previous_end = person("medicaid_child_buy_in_termination_month", year.last_year)
    # A July award protects through June of the following year. An
    # award after a termination starts a new period of eligibility.
    carry = (prior > month) & (prior <= MONTHS_IN_YEAR) & (previous_end < prior)
    # An unspecified prior state defaults to California. Compare residence
    # only when reported, since awards cannot transfer to another state.
    if carry.any() and any(
        has_input_for_period(person.simulation, name, year.last_year)
        for name in ("state_code", "state_code_str", "state_name", "state_fips")
    ):
        carry &= person.household("state_code_str", year.last_year) == person.household(
            "state_code_str", year
        )
    return carry | ((start > 0) & (start <= month))
