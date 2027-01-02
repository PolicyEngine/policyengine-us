from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._parent_pool import (
    _spouse_filing_elsewhere,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.ssi_ineligible_parent_allocation import (
    _ssi_ineligible_parent_allocation,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_reported_apart,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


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

    The last item marks the stepparents who live apart. The child is taken to
    stay with their own parent, and the stepparent's own children to leave.
    """
    spouse, elsewhere = _spouse_filing_elsewhere(person, period, ineligible_parent)
    year = period.this_year
    row = person("ssi_co_resident_spouse_index", year)
    apart = _ssi_reported_apart(person, period) & (row >= 0)
    if not np.any(apart & ineligible_parent):
        nobody = person.filled_array(False)
        return ineligible_parent, spouse, elsewhere, allowance, nobody

    spouse = where(apart, row, spouse)
    own_child = is_parent_of_any(person, year, eligible_child)
    left = apart & ~own_child & own_child[spouse]
    parents = ineligible_parent & ~left
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    stands_in = (
        ineligible_parent & left & parents[spouse] & (tax_unit[spouse] != tax_unit)
    )
    if annual_input(person, period, "ssi_ineligible_parent_allocation") is None:
        rate = _ssi_ineligible_parent_allocation(person, period, parameters, parents)
        rate = rate + where(stands_in, rate[spouse], 0)
        allowance = where(
            person.tax_unit.any(apart),
            person.tax_unit.sum(rate) / MONTHS_IN_YEAR,
            allowance,
        )
    return parents, spouse, elsewhere | stands_in, allowance, left
