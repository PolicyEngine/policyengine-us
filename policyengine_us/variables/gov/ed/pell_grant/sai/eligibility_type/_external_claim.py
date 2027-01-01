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
    if year == period:
        # Even with award-year inputs the child had to live in the home
        # two years earlier (IRC 2(b)(1)(A)(i)).
        born = person("age", period) >= 2
        qualifying = person("is_qualifying_child_dependent", period) | person(
            "is_permanently_and_totally_disabled", period
        )
    else:
        limits = parameters(year).gov.irs.dependent.ineligible_age
        student = person("is_full_time_student", year)
        # An age that isn't entered for the earlier year reads as 40. Nobody was
        # older then than in the award year, so count back from that age instead.
        age = person("age", year)
        award_year_age = person("age", period)
        years_between = period.start.year - year.start.year
        age = where(age > award_year_age, award_year_age - years_between, age)
        limit = where(student, limits.student, limits.non_student)
        born = age >= 0
        qualifying = (age < limit) | person("is_permanently_and_totally_disabled", year)

    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    open_slot = (first == 0) | (second == 0) | (first == second)
    home_first, home_second = co_resident_parent_indices(person, period)
    children = dependent & qualifying & ~claimant_at_home
    candidates = children & open_slot & (home_first < 0) & (home_second < 0)
    alternatives = dependent & qualifying & open_slot & ~candidates
    # A younger child can't be the one who lived there, but can explain a count.
    return children & born, candidates & born, alternatives
