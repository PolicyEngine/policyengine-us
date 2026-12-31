from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
)


def _entered_or(person, name, year, default):
    """A yearly entry, or ``default`` for people without one of their own.

    An entry for one person stores false for everybody without one, also in a
    variable that is worked out from the entered one.
    """
    simulation = person.simulation
    if not has_input_for_period(simulation, name, year):
        return default
    value = person(name, year)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    entered = []
    for row in ((situation or {}).get("people") or {}).values():
        entry = row.get(name)
        if isinstance(entry, dict):
            entry = entry.get(str(year), entry.get(year.start.year))
        entered.append(entry is not None)
    # Without an entry on any row, the values were set for everybody.
    if not any(entered) or person.count % len(entered):
        return value
    return where(np.tile(entered, person.count // len(entered)), value, default)


def _in_k12_school(person, year):
    # The defaults here and below are those of the variables without any entry.
    age = person("age", year)
    return _entered_or(person, "is_in_k12_school", year, (age >= 5) & (age <= 17))


def full_time_student(person, year):
    attends = _in_k12_school(person, year) | person("is_in_secondary_school", year)
    attends = attends | person("is_full_time_college_student", year)
    return _entered_or(person, "is_full_time_student", year, attends)


def student_earnings_status(person, year, p):
    """Return pupils with an exclusion and pupils with unresolved residence."""
    age = person("age", year)
    under_limit = age < p.dependent_student_age_limit
    in_k12 = _in_k12_school(person, year)
    in_college = person("is_full_time_college_student", year)
    full_time = _entered_or(person, "is_full_time_student", year, in_k12 | in_college)
    pupil = under_limit & (in_k12 | person("is_in_secondary_school", year)) & full_time
    status = person("nh_ccap_specified_relative_status", year)
    unknown = status == status.possible_values.UNKNOWN
    relative = status == status.possible_values.LIVES_WITH_RELATIVE
    first, second = co_resident_parent_indices(person, year)
    linked = (first >= 0) | (second >= 0)
    missing = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)

    # A count may include grown children. Require it to cover both groups.
    home = person.household
    younger = np.zeros(person.count, dtype=int)
    others = np.zeros(person.count, dtype=int)
    rows = np.arange(person.count)
    for member in household_member_indices(person):
        other = (member >= 0) & (member != rows)
        # Each known child occupies one place in either estimate, even
        # when a grown child falls outside the imputed age gap.
        named = (first[member] == rows) | (second[member] == rows)
        younger += other & (named | (age - age[member] >= PARENT_AGE_GAP))
        others += other & (named | under_limit[member])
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
