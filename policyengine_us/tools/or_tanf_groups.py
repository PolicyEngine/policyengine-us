from policyengine_core.periods import instant, period
from policyengine_us.variables.household.demographic.person.is_citizen_or_legal_immigrant import (
    is_citizen_or_legal_immigrant,
)
import numpy as np


def mark_missing_citizenship_overrides(situation, default_period):
    """Record omitted person inputs before the builder fills them with false."""
    people = situation.get("people")
    if not isinstance(people, dict) or len(people) < 2:
        return

    variable = "is_citizen_or_legal_immigrant"
    years_by_person = []
    for person in people.values():
        if not isinstance(person, dict):
            return
        values = person.get(variable)
        if not isinstance(values, dict):
            values = {default_period: values}
        try:
            years_by_person.append(
                {
                    period(key).this_year
                    for key, value in values.items()
                    if value is not None
                }
            )
        except (TypeError, ValueError):
            return  # The builder validates input periods.

    overridden = set().union(*years_by_person)
    for parallel_axes in situation.get("axes") or ():
        for axis in parallel_axes:
            if axis.get("name") == variable:
                year = period(axis.get("period") or default_period).this_year
                years_by_person[axis.get("index", 0)].add(year)
                overridden.add(year)

    for person, supplied in zip(people.values(), years_by_person):
        missing = {str(year): True for year in overridden - supplied}
        if missing:
            person["or_tanf_citizenship_override_missing"] = missing


def meets_citizenship(person, year, parameters):
    return np.where(
        person("or_tanf_citizenship_override_missing", year),
        is_citizen_or_legal_immigrant.formula(person, year, parameters),
        person("is_citizen_or_legal_immigrant", year),
    )


def need_group_members(person, period):
    # An SSI cash recipient remains in the household but leaves the need group.
    return person("ssi", period) <= 0


def need_group_size(spm_unit, period, in_need_group):
    size = spm_unit("spm_unit_size", period.this_year)
    return size - spm_unit.sum(~in_need_group).astype(int)


def benefit_group_size(spm_unit, need_size, ineligible_noncitizen):
    return need_size - spm_unit.sum(ineligible_noncitizen).astype(int)


def standards_parameters(period, parameters):
    # July's monthly standard uses the chart retroactively effective July 6.
    date = max(period.start, instant("2020-07-06"))
    return parameters(date).gov.states["or"].odhs.tanf


def adult_payment_standard(size, p):
    max_size = p.maximum_need_group_size
    size_capped = np.clip(size, 1, max_size)
    additional_people = np.maximum(size - max_size, 0)
    base_amount = p.payment_standard.amount[size_capped]
    additional_amount = additional_people * p.payment_standard.additional_person
    return base_amount + additional_amount


def child_only_payment_standard(size, household_size, p):
    # The chart ends with the 9+ benefit-group row and 10+ household column.
    max_size = p.maximum_need_group_size
    row = np.clip(size, 1, max_size - 1)
    column = np.clip(household_size, 2, max_size)
    amount = p.payment_standard.child_only_amount[row][column]
    return np.where((size > 0) & (household_size >= 2), amount, 0)
