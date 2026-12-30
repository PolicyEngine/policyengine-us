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
    household_member_indices,
)


def _possible_parent_outside_budget(person, year):
    """The parental budget includes other tax units only through spouses."""
    first, second = co_resident_parent_indices(person, year)
    unknown = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    spouse = _ssi_spouse_index(person, year)
    unit = person.tax_unit.reference_entity.members_entity_id
    age = person("age", year)
    possible = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        partner = spouse[member]
        covered = (partner >= 0) & (unit[partner] == unit)
        possible |= (
            (member >= 0)
            & (age[member] >= age + PARENT_AGE_GAP)
            & (unit[member] != unit)
            & ~covered
            & (unknown | (first == member) | (second == member))
        )
    return possible


def monthly_child_status(person, period, *, include_birthday=False, fallback=None):
    """Use each person's entered age, retaining annual status on missing rows."""
    if fallback is None:
        fallback = person("is_child", period.this_year)
    entered = monthly_input(person, period, "monthly_age")
    if entered is None:
        return fallback
    age = person("age_in_month", period)
    child = age < 18
    supplied = (entered > 0) | person(
        "medicaid_ltss_monthly_age_explicit_marker", period
    )
    if include_birthday:
        annual_child = person("is_child", period.this_year)
        # 20 CFR 416.1165(g)(7) and He-W 652.03(q) include the birthday month.
        # Use yearly child status if this person's previous age is missing.
        previous = monthly_input(person, period.last_month, "monthly_age")
        if previous is None:
            was_child = annual_child
        else:
            missing = (previous == 0) & ~person(
                "medicaid_ltss_monthly_age_explicit_marker", period.last_month
            )
            was_child = (previous == 17) | (missing & annual_child)
        child = child | ((entered == 18) & was_child)
        # At yearly age 18 keep fallback for a possible parent outside the budget.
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
    return child & ~_ssi_is_married(person, year) & ~person("is_household_head", year)
