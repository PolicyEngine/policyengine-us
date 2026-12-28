"""Expected children that pregnant members add to a MAGI household size."""

from policyengine_us.model_api import where
from policyengine_us.variables.gov.hhs.medicaid.income._household_sum import (
    medicaid_household_sum,
)


def expected_children_from_other_members(person, period, counted):
    """Sum ``counted`` over the other members of each person's MAGI household.

    ``counted`` is what each person adds to the household size of another
    member: their expected children, capped at the state's election under
    42 CFR 435.603(b). Medicaid and CHIP make that election separately (plan
    pages S10 and CS15), so medicaid_household_pregnancies and
    chip_household_size each pass their own capped count.
    """
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    head_spouse_count = person.tax_unit("head_spouse_count", period)
    joint = head_or_spouse & (head_spouse_count == 2)
    same_unit_spouse = joint * (person.tax_unit.sum(head_or_spouse * counted) - counted)
    cohabitating_separate = person.tax_unit("cohabitating_spouses", period) & (
        head_spouse_count == 1
    )
    separate_spouse = where(
        cohabitating_separate
        & (head_or_spouse | person("claimed_as_dependent_on_another_return", period)),
        person.marital_unit.sum(counted) - counted,
        0,
    )
    household = medicaid_household_sum(
        person,
        period,
        counted,
        same_unit_spouse + separate_spouse,
        person.tax_unit.sum(head_or_spouse * separate_spouse),
    )
    # The household sum includes the person's own capped count.
    return household - counted
