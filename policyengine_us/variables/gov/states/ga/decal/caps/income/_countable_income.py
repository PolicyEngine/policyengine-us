import numpy as np
from policyengine_core.variables import QuantityType
from policyengine_us.model_api import (
    MONTH,
    MONTHS_IN_YEAR,
    YEAR,
    StateCode,
    add,
    has_input_for_period,
    max_,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


CENTS_PER_DOLLAR = 100

# Someone less than this many years older isn't taken for a child's parent, as in
# is_parent_for_medicaid_nfc. An assumption about missing entries, not a rule.
PARENT_AGE_GAP = 15


def adults_outside_family(person, period):
    """Adults whom the entries rule out as a parent in the CAPS family unit.

    CAPS/00-5, 5.4: parents, their spouses and children of 17 or younger make
    up the family unit. An adult who may be a second parent stays in it, and so
    does a grandparent with custody (5.4.3, Multi-Generational Households, C).
    """
    if period.start < (2016, 10, 1):
        return np.zeros(person.count, dtype=bool)
    year = period.this_year
    spm_unit = person.spm_unit
    minor = person("is_child", year) & ~person("is_in_foster_care", period)
    parent = person("ga_caps_is_parent", period)
    caretaker = parent | person("is_grandparent_raising_grandchild", year)
    other_adult = (
        person("is_adult", year)
        & ~caretaker
        & ~person.marital_unit.any(caretaker)
        & spm_unit.any(parent)
    )
    first_id = person("parent_1_id", year)
    second_id = person("parent_2_id", year)
    first, second = co_resident_parent_indices(person, period)
    own = np.arange(person.count)
    age = person("age", year)
    # Reports a child whom nobody's ids name.
    reports_child = person("own_children_in_household", year) > linked_child_count(
        person, year
    )
    # The parent, or the grown child, of a parent who does so can't be the second
    # parent of a child without ids.
    reporting = parent & reports_child
    kin = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(spm_unit):
        named = (first[member] == own) | (second[member] == own)
        names = (first == member) | (second == member)
        kin |= (member >= 0) & reporting[member] & (named | names)
    may_be_parent = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(spm_unit):
        child = (member >= 0) & minor[member]
        named = (first[member] == own) | (second[member] == own)
        no_ids = (first_id[member] == 0) & (second_id[member] == 0)
        both_ids = (
            (first_id[member] != 0)
            & (second_id[member] != 0)
            & (first_id[member] != second_id[member])
        )
        # A parent at home whom the child's ids name.
        known = np.maximum(first[member], second[member])
        sibling = (first == known) | (second == known)
        grandparent = (first[known] == own) | (second[known] == own)
        related = (known >= 0) & (sibling | grandparent)
        too_young = age - age[member] < PARENT_AGE_GAP
        unlikely = ~reports_child & (too_young | (no_ids & kin))
        ruled_out = ~named & (both_ids | related | unlikely)
        may_be_parent |= child & ~ruled_out
    return other_adult & ~may_be_parent


def monthly_countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.ga.decal.caps.income.countable_income
    person = spm_unit.members
    is_adult = person("is_adult", period.this_year) & ~adults_outside_family(
        person, period
    )
    income = add(person, period, p.sources)
    for source in p.business_sources:
        income = income + max_(person(source, period), 0)
    return spm_unit.sum(income * is_adult)


def annual_countable_income_cents(spm_unit, period, parameters):
    gov = parameters(period).gov
    simulation = spm_unit.simulation
    variable = "ga_caps_countable_income"
    assessment = spm_unit.entity.get_variable(variable)

    # The shared function identifies the standard formula across system loads.
    if (
        assessment.get_formula(period) is not monthly_countable_income
        or assessment.definition_period != MONTH
        or assessment.defined_for != StateCode.GA.value
        or assessment.is_neutralized
        or getattr(gov.abolitions, variable, False)
        or has_input_for_period(simulation, variable, period)
    ):
        monthly_income = spm_unit(variable, period).astype(np.float64)
        return np.rint(monthly_income * (MONTHS_IN_YEAR * CENTS_PER_DOLLAR))

    person = spm_unit.members
    is_adult = person("is_adult", period.this_year) & ~adults_outside_family(
        person, period
    )
    person_cents = 0
    p = gov.states.ga.decal.caps.income.countable_income
    for source in [*p.sources, *p.business_sources]:
        source_variable = person.entity.get_variable(source)
        if (
            source_variable.definition_period == YEAR
            and source_variable.quantity_type != QuantityType.STOCK
            and not has_input_for_period(simulation, source, period)
        ):
            annual_income = person(source, period.this_year).astype(np.float64)
        else:
            # Monthly sources and period-specific overrides follow the assessment month.
            monthly_income = person(source, period).astype(np.float64)
            annual_income = monthly_income * MONTHS_IN_YEAR
        cents = np.rint(annual_income * CENTS_PER_DOLLAR)
        if source in p.business_sources:
            cents = max_(cents, 0)
        person_cents = person_cents + cents
    return spm_unit.sum(person_cents * is_adult)
