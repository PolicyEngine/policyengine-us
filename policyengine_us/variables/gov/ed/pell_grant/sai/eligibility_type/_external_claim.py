from policyengine_us.model_api import np, where
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def children_claimed_elsewhere(person, period, year, parameters):
    """Return children claimed away, potential children of an unnamed
    resident parent, and other dependents who could explain an own-child count.
    """
    dependent = person("is_tax_unit_dependent", period)
    household = person.household.reference_entity.members_entity_id
    claimant_at_home = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.tax_unit):
        claimant_at_home |= (
            (member >= 0) & ~dependent[member] & (household[member] == household)
        )
    # IRC 152(c)(3). Keep award-year roles even when the earlier age applies.
    qualifying = person("is_qualifying_child_dependent", period) | person(
        "is_permanently_and_totally_disabled", period
    )
    if year != period:
        limits = parameters(year).gov.irs.dependent.ineligible_age
        student = person("is_full_time_student", year)
        under_limit = person("age", year) < where(
            student, limits.student, limits.non_student
        )
        qualifying = (
            qualifying
            | under_limit
            | person("is_permanently_and_totally_disabled", year)
        )

    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    open_slot = (first == 0) | (second == 0) | (first == second)
    home_first, home_second = co_resident_parent_indices(person, period)
    children = dependent & qualifying & ~claimant_at_home
    candidates = children & open_slot & (home_first < 0) & (home_second < 0)
    alternatives = dependent & qualifying & open_slot & ~candidates
    return children, candidates, alternatives
