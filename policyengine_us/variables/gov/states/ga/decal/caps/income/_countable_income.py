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
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    possible_parent,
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
    reports_child = possible_parent(person, year)
    # The parent, or the grown child, of a parent who does so can't be the second
    # parent of a child without ids.
    reporting = parent & reports_child
    # Without parent IDs, a count identifies the children only when it
    # accounts for every possible child at home, across all tax returns.
    possible_children = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        possible_children += (member >= 0) & (age - age[member] >= PARENT_AGE_GAP)
    accounts_for_all = (
        reporting
        & ~person.household.any(has_parent_ids(person, year))
        & (person("own_children_in_household", year) == possible_children)
    )
    kin = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(spm_unit):
        named = (first[member] == own) | (second[member] == own)
        names = (first == member) | (second == member)
        counted = accounts_for_all[member] & (age[member] - age >= PARENT_AGE_GAP)
        kin |= (member >= 0) & reporting[member] & (named | names | counted)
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


# Two people this many years apart are taken for parent and child rather than for
# the two parents of one child, as in dc_ccsp_countable_income. An assumption
# about missing entries, not a rule.
CO_PARENT_AGE_GAP = 16


def claims_a_grandchild(person, year, without_ids):
    """Whether a person claims a grandchild rather than an own child.

    A grandmother who reports her grown daughter as an own child and claims the
    daughter's child has the same entries as a parent, but section 5.4.3 leaves
    her out of the family unit. Take her for a grandparent if somebody younger at
    home reports a child whom that person's own return doesn't carry, and if her
    count is no higher than the number of her other possible children at home.
    """
    count = np.maximum(
        person("own_children_in_household", year), person("is_parent", year)
    )
    linked = linked_child_count(person, year)
    no_ids = ~has_parent_ids(person, year)
    filer = person("is_tax_unit_head_or_spouse", year)
    carried = filer * person.tax_unit.sum(no_ids & ~filer)
    age = person("age", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    couple = person.marital_unit.reference_entity.members_entity_id
    younger_parent = np.zeros(person.count, dtype=bool)
    others = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.spm_unit):
        same_return = tax_unit[member] == tax_unit
        partner = (couple[member] == couple) | (same_return & filer & filer[member])
        younger = (member >= 0) & ~partner & (age - age[member] >= CO_PARENT_AGE_GAP)
        explained = linked[member] + np.where(same_return, 0, carried[member])
        younger_parent |= younger & (count[member] > explained)
        others += younger & no_ids[member] & ~without_ids[member]
    raises_grandchild = person("is_grandparent_raising_grandchild", year)
    return younger_parent & (count <= linked + others) & ~raises_grandchild


def counts_business_profit(person, period):
    """Identify parents for business income under CAPS section 5.4.

    An is_parent input in another household can leave this family's flags
    false. Use child counts and parent links as well when deciding whether
    the filer or spouse needs to stand in for a parent.
    """
    year = period.this_year
    family_child = person("ga_caps_eligible_child", period) & ~person(
        "is_in_foster_care", period
    )
    without_ids = family_child & ~has_parent_ids(person, year)
    parent = (linked_child_count(person, year, family_child) > 0) | (
        possible_parent(person, year)
        & person.tax_unit.any(without_ids)
        & ~claims_a_grandchild(person, year, without_ids)
    )
    head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    parent_by_marriage = head_or_spouse & person.tax_unit.any(parent & head_or_spouse)
    reports_a_child = person.spm_unit.any(
        person("is_parent", year)
        | (person("own_children_in_household", year) > 0)
        | (linked_child_count(person, year) > 0)
    )
    stand_in = head_or_spouse & person.tax_unit.any(family_child) & ~reports_a_child
    return parent | parent_by_marriage | stand_in


def monthly_countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.ga.decal.caps.income.countable_income
    person = spm_unit.members
    is_adult = person("is_adult", period.this_year) & ~adults_outside_family(
        person, period
    )
    income = add(person, period, p.sources)
    # Section 5.4 leaves grandparents and grown children out of the family unit.
    is_parent = counts_business_profit(person, period)
    for source in p.business_sources:
        income = income + max_(person(source, period), 0) * is_parent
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
    is_parent = counts_business_profit(person, period)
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
            cents = max_(cents, 0) * is_parent
        person_cents = person_cents + cents
    return spm_unit.sum(person_cents * is_adult)
