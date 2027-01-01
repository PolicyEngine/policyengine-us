from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def _ssi_has_ineligible_resident_parent(person, period):
    """Whether the child lives with an own parent, or that parent's spouse,
    who isn't eligible for SSI (20 CFR 416.1160(d) and 416.1165).

    A helper, not a variable: once one home enters a calculated variable, Core
    stores false for every other home in the simulation.
    """
    year = period.this_year
    ineligible = person("is_ssi_ineligible_parent", year)
    # A child count cannot say which child belongs to the parent.
    fallback = person.tax_unit.any(ineligible)
    linked = has_parent_ids(person, year)
    if not np.any(linked):
        return fallback

    spouse = _ssi_spouse_index(person, year)
    qualifying = ineligible | ((spouse >= 0) & ineligible[np.maximum(spouse, 0)])
    first, second = co_resident_parent_indices(person, year)
    resident = ((first >= 0) & qualifying[np.maximum(first, 0)]) | (
        (second >= 0) & qualifying[np.maximum(second, 0)]
    )

    # 0 means unknown, so one ID leaves the other parent open.
    # The test for the whole return then decides.
    one = person("parent_1_id", year)
    two = person("parent_2_id", year)
    # The IDs may name an absent parent and that parent's spouse, while the
    # other parent lives at home. So the child counts have to agree too: each
    # adult on the return reports own children, and as many children at home
    # name that adult. A count left out reads as 0 and settles nothing.
    counts = person("own_children_in_household", year)
    open_count = ~person("is_child", year) & (
        (counts == 0) | (counts != linked_child_count(person, year))
    )
    settled = (one != 0) & (two != 0) & (one != two) & ~person.tax_unit.any(open_count)
    return resident | (fallback & ~settled)
