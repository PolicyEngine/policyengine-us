from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_immigration_status_eligible import (
    _military_connection,
    _prior_status_exception,
)


def _entered(person, name, year):
    # Core fills omitted people in a supplied boolean array with False.
    sim = person.simulation
    if not has_input_for_period(sim, name, year):
        return False
    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    records = (situation or {}).get("people")
    if not records or person.count % len(records):
        return True
    supplied = []
    for record in records.values():
        value = (record or {}).get(name)
        if isinstance(value, dict):
            value = value.get(str(year), value.get(year.start.year))
        supplied.append(value is not None)
    return np.tile(supplied, person.count // len(records)) if any(supplied) else True


def attends_full_time(person, year):
    # A person's own entry decides. Without one, attendance is assumed, also
    # beside another person's entry, which makes Core store False here.
    enrolled = (
        person("is_in_k12_school", year)
        | person("is_in_secondary_school", year)
        | person("is_full_time_college_student", year)
    )
    out_of_school = ~enrolled & _entered(person, "is_in_k12_school", year)
    entered = _entered(person, "is_full_time_student", year)
    return where(entered, person("is_full_time_student", year), ~out_of_school)


def dependent_child(person, period, parameters):
    year = period.this_year
    age = person("age_in_month", period)
    secondary = person("is_in_secondary_school", year)
    limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    school_age = parameters(
        period
    ).gov.states.ne.dhhs.adc.eligibility.full_time_school_age
    # 468 NAC 2-007.10(2) and (3).
    return (age < where(secondary, limits.student, limits.non_student)) & (
        (age < school_age) | attends_full_time(person, year)
    )


class ne_adc_meets_residency_wait(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Meets or is exempt from the Nebraska ADC permanent resident wait"
    reference = "https://uscode.house.gov/us/usc/t8/s1613/#b"

    def formula(person, period, parameters):
        # Recover the annual screen only when a direct answer elsewhere
        # displaced it. Cache the family-link calculations for the year.
        status = person("immigration_status", period)
        permanent = status == status.possible_values.LEGAL_PERMANENT_RESIDENT
        wait = parameters(period).gov.hhs.tanf.five_year_bar_years
        passed = ~permanent | (person("years_since_us_entry", period) >= wait)
        quarters = parameters(
            period
        ).gov.usda.snap.eligibility.waiting_period.exceptions.qualifying_quarters
        passed |= person("snap_alien_qualifying_quarters", period) >= quarters
        if np.any(~passed):
            passed |= _prior_status_exception(person, period) | _military_connection(
                person, period, parameters
            )
        return passed


def monthly_qualification(person, period, parameters, *, grant):
    year = period.this_year
    federal_name = "is_citizen_or_legal_immigrant"
    state_name = "ne_adc_immigration_status_eligible"
    annual = person(state_name if grant else federal_name, year)
    federal_input = _entered(person, federal_name, year)
    state_input = grant and _entered(person, state_name, year)
    status = person("immigration_status", year)
    january = parameters(year).gov.dhs.immigration.qualified_noncitizen_status
    # Use the complete annual determination wherever it was calculated.
    # A supplied federal answer still goes through Nebraska's annual test.
    missing = ~federal_input if isinstance(federal_input, np.ndarray) else False
    if isinstance(state_input, np.ndarray):
        missing = missing | ~state_input
    if np.any(missing):
        citizen = status == status.possible_values.CITIZEN
        default = citizen | np.isin(status.decode_to_str(), january)
        recovered = where(federal_input, person(federal_name, year), default)
        if grant:
            recovered &= person("ne_adc_meets_residency_wait", year)
        annual = where(missing & np.logical_not(state_input), recovered, annual)

    # Pub. L. 118-42, div. G, § 209(f)(3). March remains on January's list.
    current = parameters(period.start).gov.dhs.immigration.qualified_noncitizen_status
    if "COFA_RESIDENT" not in current or "COFA_RESIDENT" in january:
        return annual
    compact = status == status.possible_values.COFA_RESIDENT
    family_member = dependent_child(person, period, parameters) | person(
        "ne_adc_caretaker", year
    )
    return annual | (
        compact & family_member & np.logical_not(federal_input | state_input)
    )


class ne_adc_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Nebraska ADC assistance unit"
    documentation = (
        "A separate adult filer is a presumed caretaker without family links. "
        "For a grown child, enter the co-resident parent's person_id as the "
        "filer's parent_1_id or parent_2_id. From age 16 a child counts only in "
        "full-time school or training. Enter is_full_time_student as false for "
        "part-time attendance and as true for training outside a school."
    )
    definition_period = MONTH
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223"
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        # 468 NAC 2-007.01 and 2-007.10.
        year = period.this_year
        if period.start < instant("2022-08-29"):
            demographic = person("is_person_demographic_tanf_eligible", period)
        else:
            demographic = dependent_child(person, period, parameters) | person(
                "is_pregnant", year
            )
        family_member = person("ne_adc_caretaker", year) | demographic
        qualified = monthly_qualification(person, period, parameters, grant=False)
        return family_member & qualified & (person("ssi", period) <= 0)
