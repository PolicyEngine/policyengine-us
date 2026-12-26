"""Split Iowa child care between a minor parent's application and the adults'.

IAC 441-170.1 defines "parent" as the parent of the child receiving child care
assistance. So a minor is the parent on the application only for care of the
minor's own child, not for a younger sibling's care. Parent ids show whose
child is in paid care. The functions for income and limits serve only SPM units
where they do (ia_cca_minor_parent_is_known).
"""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
    unlinked_parent,
)


def is_child_of(person, period, parents):
    """Whether a boolean selection of people includes a co-resident parent."""
    first, second = co_resident_parent_indices(person, period)
    return ((first >= 0) & parents[first]) | ((second >= 0) & parents[second])


def is_minor(person, period, parameters):
    """Whether each person is a minor and not a tax unit head or spouse."""
    year = period.this_year
    p = parameters(period).gov.states.ia.hhs.cca.income
    return (person("age", year) <= p.minor_earnings_age) & ~person(
        "is_tax_unit_head_or_spouse", year
    )


def is_in_paid_care(person, period):
    """Whether each person is an eligible child in care that costs something."""
    year = period.this_year
    return (
        person("ia_cca_eligible_child", period)
        & (person("childcare_hours_per_week", year) > 0)
        & (person("pre_subsidy_childcare_expenses", year) > 0)
    )


def is_in_adults_care(person, period):
    """Whether each person is a child in care on the adults' application.

    A minor parent's own application takes that parent's children. Where ids
    don't show who applies, every eligible child in care is on one application.
    """
    in_care = person("ia_cca_eligible_child", period) & (
        person("childcare_hours_per_week", period.this_year) > 0
    )
    on_adults_application = is_in_paid_care(person, period) & ~person(
        "ia_cca_in_minor_parent_family", period
    )
    is_known = person.spm_unit("ia_cca_minor_parent_is_known", period)
    return in_care & (on_adults_application | ~is_known)


def has_unlinked_child(person, period):
    """Whether each person has a child in the household whom no parent id names."""
    year = period.this_year
    own_children = person("own_children_in_household", year)
    return unlinked_parent(person, year) | (
        own_children > linked_child_count(person, year)
    )


def minor_parent_family(person, period, parameters):
    """Return the parents and all members of a minor parent's own family.

    The family is the parents of the minor's child in care and those parents'
    children. A second minor with a child whom no parent id names counts as the
    other parent if the child in care names only one.
    """
    year = period.this_year
    minor = is_minor(person, period, parameters)
    minors_child_in_care = (
        person.spm_unit("ia_cca_minor_parent_is_known", period)
        & is_in_paid_care(person, period)
        & is_child_of(person, year, minor)
    )
    has_open_id = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    is_other_parent = (
        minor
        & has_unlinked_child(person, period)
        & person.spm_unit.any(minors_child_in_care & has_open_id)
    )
    is_parent = (
        linked_child_count(person, year, minors_child_in_care) > 0
    ) | is_other_parent
    return is_parent, is_parent | is_child_of(person, year, is_parent)


def yearly_income(person, period, parameters, counts_earnings):
    """Return each person's countable income for the year, to the cent."""
    sources = parameters(period).gov.states.ia.hhs.cca.income.countable_income

    def total(variables):
        amounts = 0
        for name in variables:
            is_yearly = person.entity.get_variable(name).definition_period == YEAR
            amount = person(name, period.this_year if is_yearly else period)
            amounts = amounts + np.round(
                amount.astype(np.float64) * (1 if is_yearly else MONTHS_IN_YEAR), 2
            )
        return amounts

    # A net loss from self-employment doesn't offset other income.
    earnings = total(sources.earned_sources) + max_(
        total(sources.self_employment_sources), 0
    )
    return earnings * counts_earnings + total(sources.unearned_sources)


def adults_yearly_income(spm_unit, period, parameters):
    """Return the yearly income that counts on the adults' application."""
    person = spm_unit.members
    counts_earnings = ~is_minor(person, period, parameters)
    return spm_unit.sum(yearly_income(person, period, parameters, counts_earnings))


def is_within_fpg_limit(spm_unit, period, parameters, income, size, rate):
    """Whether yearly income doesn't exceed a rate of the poverty guideline.

    Iowa's limits change on July 1 (IAC 441-170.2(1)), so January to June use
    the previous year's guideline.
    """
    year = period.this_year
    guideline = fpg(
        size,
        spm_unit.household("state_group_str", year),
        year,
        parameters,
        year_lag=1 if period.start.month < 7 else 0,
    )
    limit_in_cents = np.floor(np.round(guideline * np.float64(rate) * 100, 4))
    return np.round(income * 100) <= limit_in_cents
