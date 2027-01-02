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
    fallback = person.tax_unit.any(ineligible)
    child = person("is_child", year)
    counts = person("own_children_in_household", year)
    away = child & person("ssi_lives_in_another_persons_household", period)
    # Without IDs, use the residence entry only when the adults' counts
    # cover all the other children and leave exactly one guest.
    home = person.household
    one_extra = (home.sum(child) == home.sum(counts * ~child) + 1) & (
        home.sum(away) == 1
    )
    linked = has_parent_ids(person, year)
    guest = away & one_extra & ~linked
    if not np.any(linked):
        return fallback & ~guest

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
    both = (one != 0) & (two != 0) & (one != two)
    # Two absent parents plus residence elsewhere identify a guest even
    # when the host didn't enter a count.
    guest |= away & both & (first < 0) & (second < 0)
    # The IDs may instead name an absent parent and that parent's spouse.
    # Check for unaccounted children on other returns in the home too.
    named = linked_child_count(person, year)
    open_count = ~child & ((counts == 0) | (counts != named))
    unaccounted = home.any(~child & (counts > named))
    settled = both & ~person.tax_unit.any(open_count) & ~unaccounted
    return resident | (fallback & ~settled & ~guest)
