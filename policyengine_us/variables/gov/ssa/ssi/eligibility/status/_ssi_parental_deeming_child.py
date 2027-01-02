import numpy as np

from policyengine_us.model_api import where
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    unlinked_parent,
)


def _possible_parent_outside_budget(person, year):
    """Check each resident against the child's parental budget."""
    first, second = co_resident_parent_indices(person, year)
    unknown = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    no_ids = ~has_parent_ids(person, year)
    unlinked = unlinked_parent(person, year)
    extra_children = person("own_children_in_household", year) > linked_child_count(
        person, year
    )
    spouse = _ssi_spouse_index(person, year)
    unit = person.tax_unit.reference_entity.members_entity_id
    age = person("age", year)
    rows = np.arange(person.count)

    possible = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        same_return = unit[member] == unit
        named = (member == first) | (member == second)
        older = age[member] >= age + PARENT_AGE_GAP
        candidate = named | (unknown & (older | extra_children[member]))
        partner = spouse[member]
        parent = named | (no_ids & unlinked[member])
        partner_parent = (
            (partner == first) | (partner == second) | (no_ids & unlinked[partner])
        )
        covered = (same_return & parent) | (
            (partner >= 0) & (unit[partner] == unit) & (~same_return | partner_parent)
        )
        possible |= (member >= 0) & (member != rows) & candidate & ~covered
    return possible


def entered_18_earlier(person, period, fallback):
    """Once an entry shows 18, later months of that year count as adult."""
    adult = np.zeros(person.count, dtype=bool)
    month = period.last_month
    while month.start.year == period.start.year and np.any(fallback & ~adult):
        entered = monthly_input(person, month, "monthly_age")
        if entered is not None:
            adult |= entered >= 18
        month = month.last_month
    return adult & fallback


def monthly_child_status(person, period, *, include_birthday=False, fallback=None):
    """Use each person's entered ages through the current month."""
    annual_child = person("is_child", period.this_year)
    if fallback is None:
        fallback = annual_child
    adult = entered_18_earlier(person, period, fallback | annual_child)
    fallback = fallback & ~adult
    entered = monthly_input(person, period, "monthly_age")
    if entered is None:
        return fallback
    age = person("age_in_month", period)
    child = (age < 18) & ~adult
    supplied = (entered > 0) | person(
        "medicaid_ltss_monthly_age_explicit_marker", period
    )
    if include_birthday:
        # 20 CFR 416.1165(g)(7) and He-W 652.03(q) include the birthday month.
        # Use yearly child status if this person's previous age is missing.
        previous = monthly_input(person, period.last_month, "monthly_age")
        if previous is None:
            was_child = annual_child
        else:
            missing = (previous == 0) & ~person(
                "medicaid_ltss_monthly_age_explicit_marker", period.last_month
            )
            was_child = (np.floor(previous) == 17) | (missing & annual_child)
        child = child | ((np.floor(entered) == 18) & was_child & ~adult)
        # At yearly age 18 keep fallback for a missed parent on either return.
        changed = supplied & child & ~annual_child
        if np.any(changed):
            outside = _possible_parent_outside_budget(person, period.this_year)
            supplied = supplied & ~(changed & outside)
    return where(supplied, child, fallback)


def _ssi_parental_deeming_child(person, period, *, child=None):
    # SSI excludes married minors and minors who head a household.
    # 42 USC 1382c(c), (f)(2)(A) and 20 CFR 416.1101, 416.1165, 416.1856.
    year = period.this_year
    if child is None:
        child = person("is_child", year)
    return (
        child
        & ~_ssi_is_married(person, year)
        & ~person("is_household_head", year)
        # POMS SI 01310.140 B.1.b requires a shared residence.
        # The annual flag excludes people receiving free shelter all month.
        & ~person.household("is_homeless", year)
    )
