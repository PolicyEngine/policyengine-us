from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    _ssi_parental_deeming_child,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.is_ssi_ineligible_parent import (
    _ssi_ineligible_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    is_parent_of_any,
    unlinked_parent,
)


def medicaid_parental_deeming_children(person, period, state):
    """Identify children for both the income and spenddown budgets."""
    year = period.this_year
    children = _ssi_parental_deeming_child(person, year)
    missouri = state == "MO"
    if np.any(missouri):
        # MHABD 0805.020.05 excludes a married child living with their spouse.
        missouri_children = person("is_child", year) & ~_ssi_is_married(
            person, year, co_resident=True
        )
        children = where(missouri, missouri_children, children)
    # M0530.002(B) uses age 21 for ABD deeming.
    children = where(state == "VA", person("age", year) < 21, children)
    return (
        children
        & person("is_ssi_aged_blind_disabled", year)
        & person("is_medicaid_immigration_status_eligible", year)
    )


def medicaid_parental_deeming_parents(person, period, parameters, state, children):
    """Identify parents for both the income and spenddown budgets."""
    year = period.this_year
    virginia = state == "VA"
    missouri = state == "MO"
    ineligible_parent = person("is_ssi_ineligible_parent", year)
    if np.any(missouri & children):
        if annual_input(person, period, "is_ssi_ineligible_parent") is None:
            state_parents = _ssi_ineligible_parent(
                person, year, parameters, missouri & children
            )
            ineligible_parent = where(missouri, state_parents, ineligible_parent)
    if np.any(missouri):
        # MHABD 0805.020.15 uses natural or adoptive parents.
        ineligible_parent = ineligible_parent & (
            ~missouri | is_parent_of_any(person, year, missouri & children)
        )

    if np.any(virginia):
        # M0530.300(B) uses co-resident parents ineligible for Medicaid.
        related = is_parent_of_any(person, year, virginia & children)
        va_parents = related & ~person("va_medicaid_parent_eligible", year)
        ineligible_parent = where(virginia, va_parents, ineligible_parent)
    return ineligible_parent


def va_deeming_parent_rows(person, period, parents, children):
    """Resolve named parents and share a budget with unlinked siblings."""
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    first = where((first >= 0) & parents[first], first, -1)
    second = where((second >= 0) & parents[second], second, -1)
    named = children & has_parent_ids(person, year)
    mixed = children & ~named & person.household.any(named)
    if not np.any(mixed):
        return first, second, named

    # Keep the tax-unit proxy for missing links. When it identifies up to
    # two co-resident parents, use their rows so the linked and unlinked
    # children share the same budget.
    possible = parents & unlinked_parent(person, year)
    tax_unit = person.tax_unit
    count = tax_unit.sum(possible)
    indices = np.arange(person.count)
    first_proxy = tax_unit.min(where(possible, indices, person.count)).astype(int)
    last_proxy = tax_unit.max(where(possible, indices, -1)).astype(int)
    household = person.household.reference_entity.members_entity_id
    co_resident = (last_proxy >= 0) & (household[last_proxy] == household)
    co_resident &= household[min_(first_proxy, person.count - 1)] == household
    use_proxy = mixed & co_resident & (count <= 2)
    return (
        where(use_proxy, first_proxy, first),
        where(use_proxy & (count == 2), last_proxy, second),
        named | use_proxy,
    )
