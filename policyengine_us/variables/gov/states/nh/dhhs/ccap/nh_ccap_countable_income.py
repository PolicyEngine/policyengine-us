from policyengine_us.model_api import *


def annual_countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
    person = spm_unit.members
    year = period.this_year
    # K-12 attendance at ages 18 and 19 represents secondary school.
    in_school = person("is_in_k12_school", year) | person(
        "is_in_secondary_school", year
    )
    dependent_student = (
        person("nh_ccap_lives_with_specified_relative", year)
        & (person("age", year) < p.dependent_student_age_limit)
        & in_school
        & person("is_full_time_student", year)
    )
    # Pool annual sources before prorating. Dividing each member's
    # float32 wages first can push an exact limit into the next step.
    annual = np.zeros(person.count, dtype=np.float64)
    ambiguous = np.zeros(person.count, dtype=bool)
    for source in p.earned_sources + p.sources:
        amount = person(source, year)
        if source in p.earned_sources:
            amount = where(dependent_student, 0, amount)
        # Adjacent cents can have identical float32 representations.
        ambiguous |= np.abs(np.spacing(amount)) > 0.01
        annual += np.round(amount.astype(np.float64), 2)
    return np.round(spm_unit.sum(annual), 2), ~spm_unit.any(ambiguous)


def monthly_income_and_override(spm_unit, period, parameters):
    name = "nh_ccap_countable_income"
    monthly = spm_unit(name, period)
    simulation = spm_unit.simulation
    supplied = np.full(spm_unit.count, has_input_for_period(simulation, name, period))
    if not supplied.any():
        return monthly, supplied

    # Core fills omitted units with zero when a different unit enters income.
    # A directly supplied array covers every unit. Axes repeat units in order.
    situation = (
        simulation.situation_input
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    units = situation.get("spm_units", {})
    entries = [str(period) in unit.get(name, {}) for unit in units.values()]
    if any(entries) and not all(entries) and spm_unit.count % len(entries) == 0:
        supplied = np.tile(entries, spm_unit.count // len(entries))
        annual, _ = annual_countable_income(spm_unit, period, parameters)
        monthly = where(
            supplied, monthly, (annual / MONTHS_IN_YEAR).astype(monthly.dtype)
        )
    return monthly, supplied


class nh_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire Child Care Scholarship Program countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NH
    reference = (
        "https://gc.nh.gov/rules/state_agencies/he-c6900.html",
        "https://gc.nh.gov/rsa/html/XII/167/167-78.htm",
        "https://gc.nh.gov/rsa/html/XII/167/167-80.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
        return add(spm_unit, period, p.earned_sources + p.sources)

    def formula_2024(spm_unit, period, parameters):
        annual, _ = annual_countable_income(spm_unit, period, parameters)
        return annual / MONTHS_IN_YEAR
