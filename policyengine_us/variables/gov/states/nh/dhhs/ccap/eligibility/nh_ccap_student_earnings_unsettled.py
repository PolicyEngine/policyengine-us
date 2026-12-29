from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
)


def student_earnings_status(person, year, p):
    """Return pupils with an exclusion and pupils with unresolved residence."""
    age = person("age", year)
    under_limit = age < p.dependent_student_age_limit
    pupil = (
        under_limit
        & (person("is_in_k12_school", year) | person("is_in_secondary_school", year))
        & person("is_full_time_student", year)
    )
    status = person("nh_ccap_specified_relative_status", year)
    unknown = status == status.possible_values.UNKNOWN
    relative = status == status.possible_values.LIVES_WITH_RELATIVE
    first, second = co_resident_parent_indices(person, year)
    linked = (first >= 0) | (second >= 0)
    missing = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)

    # A count may include grown children. Require it to cover both groups.
    home = person.household
    younger = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        younger += (member >= 0) & (age - age[member] >= PARENT_AGE_GAP)
    others = home.sum(under_limit) - under_limit
    own = person("own_children_in_household", year)
    adult = person("is_adult", year)
    covers = adult & (own >= max_(1, max_(others, younger)))
    counted = missing & (home.max(where(covers, age, 0)) > age)
    older = home.max(where(adult, age, 0)) > age
    excluded = pupil & (relative | (unknown & (linked | counted)))
    return excluded, pupil & unknown & ~linked & ~counted & older


class nh_ccap_student_earnings_unsettled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.NH
    label = "New Hampshire child care scholarship student earnings are unresolved"
    reference = "https://gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula_2024(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
        person = spm_unit.members
        excluded, unresolved = student_earnings_status(person, period, p)
        # Check each source before netting. Treatment of losses is unverified.
        unsettled = np.zeros(person.count, dtype=bool)
        for source in p.earned_sources:
            amount = person(source, period)
            unsettled |= (unresolved & (amount != 0)) | (excluded & (amount < 0))
        return spm_unit.any(unsettled)
