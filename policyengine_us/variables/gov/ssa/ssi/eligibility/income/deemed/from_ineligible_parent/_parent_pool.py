from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.ssi_ineligible_parent_allocation import (
    _ssi_ineligible_parent_allocation,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_reported_apart,
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


def _spouse_filing_elsewhere(person, period, ineligible_parent):
    """Each person's spouse row, and whether it is a deeming spouse in another unit.

    20 CFR 416.1160(d): a parent's spouse who lives with the child is an
    ineligible parent too. When that spouse files in another tax unit, their
    income still joins the parent's (416.1165), as the couple rate in
    ssi_ineligible_parent_allocation assumes.
    """
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    elsewhere = (
        ineligible_parent
        & (spouse >= 0)
        & ineligible_parent[safe_spouse]
        & (tax_unit[safe_spouse] != tax_unit)
    )
    return safe_spouse, elsewhere


def _deeming_parents(
    person, period, parameters, ineligible_parent, eligible_child, allowance
):
    """The month's deeming parents, spouse rows, spouses elsewhere and allowance.

    20 CFR 416.1160(d) counts a parent's spouse only as somebody "who lives
    with" the parent (416.1101). In a month that either spouse enters as apart,
    a stepparent's income stays out, and the child's own parent keeps the rate
    for one parent (416.1165(d)(3)(ii)). If the stepparent's return lists the
    child, the own parent's income joins from the other return. Of the child's
    two parents on separate returns, the one whose return lists the child
    counts. On a joint return both count, as the entry doesn't say who left.
    """
    spouse, elsewhere = _spouse_filing_elsewhere(person, period, ineligible_parent)
    apart = _ssi_reported_apart(person, period)
    if not np.any(apart & ineligible_parent):
        return ineligible_parent, spouse, elsewhere, allowance

    year = period.this_year
    row = person("ssi_co_resident_spouse_index", year)
    spouse = np.maximum(row, 0)
    own_child = is_parent_of_any(person, year, eligible_child)
    stepparent = apart & (row >= 0) & ~own_child & own_child[spouse]
    parents = ineligible_parent & ~stepparent
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    stands_in = (
        ineligible_parent
        & stepparent
        & parents[spouse]
        & (tax_unit[spouse] != tax_unit)
    )
    if annual_input(person, period, "ssi_ineligible_parent_allocation") is None:
        rate = _ssi_ineligible_parent_allocation(person, period, parameters, parents)
        rate = rate + where(stands_in, rate[spouse], 0)
        allowance = where(
            person.tax_unit.any(apart),
            person.tax_unit.sum(rate) / MONTHS_IN_YEAR,
            allowance,
        )
    return parents, spouse, elsewhere | stands_in, allowance


def _with_spouse_unit(person, safe_spouse, elsewhere, unit_values):
    """A tax unit's values plus those of the unit a deeming spouse files in.

    When spouses in two tax units pool their income, each unit deems the whole
    pool, so its eligible children and its ineligible children's allocations
    must include the other unit's: 416.1165(e)(2) divides "the parental income
    to be deemed equally among those eligible children", and 416.1165(b)
    allocates for "each ineligible child in the household".
    """
    return unit_values + person.tax_unit.sum(
        where(elsewhere, unit_values[safe_spouse], 0)
    )
