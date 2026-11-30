from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.is_ssi_ineligible_parent import (
    _ssi_ineligible_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


def medicaid_parental_deeming_children(person, period, state, default_children):
    """Identify blind or disabled children under the applicable state rules."""
    year = period.this_year
    children = default_children
    missouri = state == "MO"
    if np.any(missouri):
        # MHABD 0805.020.05 excludes a married child living with their spouse.
        missouri_children = person("is_child", year) & ~_ssi_is_married(
            person, year, co_resident=True
        )
        children = where(missouri, missouri_children, children)
    # M0530.002(B) uses age 21 for ABD deeming.
    children = where(state == "VA", person("age", year) < 21, children)
    return person("is_ssi_aged_blind_disabled", year) & children


def medicaid_parental_deeming_parents(person, period, parameters, state, children):
    """Identify parents for both the income and spenddown budgets."""
    year = period.this_year
    ineligible_parent = person("is_ssi_ineligible_parent", year)
    own_parents_only = (state == "MO") | (state == "VA")
    if np.any(own_parents_only & children) and (
        annual_input(person, period, "is_ssi_ineligible_parent") is None
    ):
        state_parents = _ssi_ineligible_parent(
            person, year, parameters, own_parents_only & children
        )
        ineligible_parent = where(own_parents_only, state_parents, ineligible_parent)

    # MHABD 0805.020.15 and M0530.300(B) use natural or adoptive parents.
    return ineligible_parent & (
        ~own_parents_only | is_parent_of_any(person, year, children)
    )
