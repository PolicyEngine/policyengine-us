from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility._pregnancy import (
    dependent_child,
)
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_immigration_status_eligible import (
    passes_waiting_period,
)


def _entered(person, name, period):
    # Core fills omitted people in a supplied boolean array with False.
    sim = person.simulation
    if not has_input_for_period(sim, name, period):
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
            # An entry for the year counts for each of its months.
            year = period.start.year
            value = value.get(str(period), value.get(str(year), value.get(year)))
        supplied.append(value is not None)
    return np.tile(supplied, person.count // len(records)) if any(supplied) else True


def monthly_qualification(person, period, parameters, *, grant):
    year = period.this_year
    federal_name = "is_citizen_or_legal_immigrant"
    state_name = "ne_adc_immigration_status_eligible"
    annual = person(state_name if grant else federal_name, year)
    # Pub. L. 118-42, div. G, § 209(f)(3). Only adjust months where
    # the January list misses Compact residents at the start of the month.
    current = parameters(period.start).gov.dhs.immigration.qualified_noncitizen_status
    january = parameters(year).gov.dhs.immigration.qualified_noncitizen_status
    if "COFA_RESIDENT" not in current or "COFA_RESIDENT" in january:
        return annual
    status = person("immigration_status", year)
    limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    child = person("age_in_month", period) < where(
        person("is_in_secondary_school", period), limits.student, limits.non_student
    )
    compact_child = child & (status == status.possible_values.COFA_RESIDENT)
    federal_input = _entered(person, federal_name, year)
    state_input = grant and _entered(person, state_name, year)
    override = federal_input | state_input
    if not isinstance(override, np.ndarray):
        return annual if override else annual | compact_child

    # For sparse inputs, restore the annual rules for omitted people in
    # the child's unit, including the permanent-resident test for parents.
    citizen = status == status.possible_values.CITIZEN
    default = citizen | np.isin(status.decode_to_str(), january) | compact_child
    qualified = where(federal_input, person(federal_name, year), default)
    if grant:
        permanent = status == status.possible_values.LEGAL_PERMANENT_RESIDENT
        wait = parameters(year).gov.hhs.tanf.five_year_bar_years
        meets_wait = person("years_since_us_entry", year) >= wait
        credited = person("snap_alien_qualifying_quarters", year) >= 40
        eligible = qualified & (~permanent | meets_wait | credited)
        qualified = where(state_input, annual, eligible)
    return where(person.spm_unit.any(compact_child), qualified, annual)


def calculated_unit_member(person, period, parameters, *, qualified=None):
    # 468 NAC 2-007.01 and 2-007.10.
    year = period.this_year
    family_member = person("ne_adc_caretaker", year) | person(
        "is_person_demographic_tanf_eligible", period
    )
    if period.start.year >= FIRST_MODELED_YEAR:
        # Federal eligibility uses annual age and can omit the child
        # even in the months leading up to the birthday.
        family_member = family_member | dependent_child(person, period, parameters)
    if qualified is None:
        qualified = monthly_qualification(person, period, parameters, grant=False)
    return family_member & qualified & (person("ssi", period) <= 0)


def covered_by_grant(person, period, parameters):
    """Whether a paid ADC grant covers each person in this month.

    An entry applies only to that person. Calculate each missing answer
    from that person's circumstances.
    """
    year = period.this_year
    federal = monthly_qualification(person, period, parameters, grant=False)
    entered = _entered(person, "is_citizen_or_legal_immigrant", year)
    if isinstance(entered, np.ndarray):
        status = person("immigration_status", year)
        legal = parameters(year).gov.dhs.immigration.qualified_noncitizen_status
        own = (status == status.possible_values.CITIZEN) | np.isin(
            status.decode_to_str(), legal
        )
        # Keep any monthly qualification for Compact residents.
        federal = where(entered, federal, federal | own)

    member = where(
        _entered(person, "ne_adc_unit_member", period),
        person("ne_adc_unit_member", period),
        calculated_unit_member(person, period, parameters, qualified=federal),
    )
    qualified = where(
        _entered(person, "ne_adc_immigration_status_eligible", year),
        monthly_qualification(person, period, parameters, grant=True),
        federal & passes_waiting_period(person, year, parameters),
    )
    return member & qualified


def months_covered_by_grant(person, year, parameters):
    """Whether a paid ADC grant covers each person, for each month of the year.

    Somebody else's answer turns a blank one into a no, and the calculated grant
    into zero. Then nothing shows the months of an entered yearly grant. So a blank
    answer counts as a yes only for a person covered in every month left blank.
    """
    name = "ne_adc_unit_member"
    months = year.get_subperiods(MONTH)
    covered = [covered_by_grant(person, month, parameters) for month in months]
    every_blank_month = np.logical_and.reduce(
        [yes | _entered(person, name, month) for yes, month in zip(covered, months)]
    )
    return [
        yes & (person(name, month) | every_blank_month)
        for yes, month in zip(covered, months)
    ]


class ne_adc_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Nebraska ADC assistance unit"
    definition_period = MONTH
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223"
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        return calculated_unit_member(person, period, parameters)
