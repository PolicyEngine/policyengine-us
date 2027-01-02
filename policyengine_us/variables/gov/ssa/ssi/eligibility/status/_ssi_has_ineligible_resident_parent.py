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
    return _ssi_resident_parent_status(person, period)[0]


def _ssi_resident_parent_status(person, period):
    """Return the parent test and whether to retain the return's arrangement."""
    year = period.this_year
    ineligible = person("is_ssi_ineligible_parent", year)
    fallback = person.tax_unit.any(ineligible)
    child = person("is_child", year)
    counts = person("own_children_in_household", year)
    away = child & person("ssi_lives_in_another_persons_household", period)
    home = person.household
    linked = has_parent_ids(person, year)
    only_away = away & (home.sum(away) == 1)
    # The support entries cannot identify which of two unlinked children
    # belongs to the parent. Keep the return's arrangement and income sharing.
    competing = (
        away
        & ~linked
        & (person.tax_unit.sum(child & ~linked) == 2)
        & (person.tax_unit.sum(counts * ~child) == 1)
    )
    # An extra child on another return doesn't use this return's count.
    if not np.any(linked):
        extra_on_return = person.tax_unit.sum(child) > person.tax_unit.sum(
            counts * ~child
        )
        guest = (
            only_away
            & extra_on_return
            & (home.sum(counts * ~child) > 0)
            & ~competing
            & (home.sum(child) == home.sum(counts * ~child) + 1)
        )
        return fallback & ~guest, competing

    spouse = _ssi_spouse_index(person, year)
    qualifying = ineligible | ((spouse >= 0) & ineligible[np.maximum(spouse, 0)])
    first, second = co_resident_parent_indices(person, year)
    resident = ((first >= 0) & qualifying[np.maximum(first, 0)]) | (
        (second >= 0) & qualifying[np.maximum(second, 0)]
    )

    one = person("parent_1_id", year)
    two = person("parent_2_id", year)
    both = (one != 0) & (two != 0) & (one != two)
    named = linked_child_count(person, year)
    open_count = ~child & ((counts == 0) | (counts != named))
    remaining = where(child, 0, max_(counts - named, 0))
    unaccounted = home.any(remaining > 0)
    # A shared child uses one place in each parent's count. A link also
    # establishes a child when the named parent omitted the count.
    has_parent = (first >= 0) | (second >= 0)
    unmatched = child & ~has_parent
    unmatched_count = home.sum(unmatched)
    one_extra = unmatched_count == home.sum(remaining) + 1
    # A single absent ID still leaves an open slot. Use it as evidence
    # of a guest only when the other children exhaust the counts.
    exhausted = ~unaccounted & home.any(child & has_parent)
    competing &= person.tax_unit.any(remaining > 0)
    guest = (
        only_away
        & unmatched
        & ((home.sum(counts * ~child) > 0) | home.any(child & has_parent))
        & ~competing
        & one_extra
        & (~linked | exhausted)
        & (person.tax_unit.sum(unmatched) > person.tax_unit.sum(remaining))
    )
    # Two absent IDs can name an absent parent and stepparent. They cannot
    # exclude a resident whose reported children require this child.
    required = home.any(remaining >= unmatched_count)
    guest |= away & both & unmatched & ~required
    # Another child on a separate return with one open parent slot could
    # also be the worker's. Keep the return estimate until IDs settle it.
    open_slot = child & has_parent & ~both
    uncertain = (
        only_away
        & (unmatched_count == 1)
        & ~linked
        & person.tax_unit.any(ineligible & (remaining == 1))
        & home.any(open_slot)
        & ~person.tax_unit.any(open_slot)
    )
    spare = home.sum(open_slot) - linked_child_count(person, year, open_slot)
    undecided = (
        away
        & both
        & unmatched
        & ~guest
        & home.any(~child & (remaining > 0) & (remaining <= spare))
    )
    settled = both & ~person.tax_unit.any(open_count) & ~unaccounted
    return resident | (fallback & ~settled & ~guest), uncertain | undecided | competing
