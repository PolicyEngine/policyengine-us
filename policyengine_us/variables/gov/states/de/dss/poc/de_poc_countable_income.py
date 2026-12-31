from policyengine_us.model_api import *
from policyengine_us.tools.later_entries import later_entry
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)


class de_poc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware Purchase of Care countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.DE
    # PDF pages 18–20 (DSSM 11003.9.1–11003.9.3).
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=18"

    def formula(spm_unit, period, parameters):
        return monthly_income(spm_unit, period, parameters)


def outside_adults(spm_unit, period, p):
    person = spm_unit.members
    adult = (
        person("age_in_month", period) >= p.student_earned_income_exclusion.age_limit
    )
    return spm_unit.sum(adult & person("de_poc_is_outside_family", period.this_year))


def monthly_fpg(spm_unit, period, parameters, excluded):
    guideline = spm_unit("spm_unit_fpg", period)
    if not np.any(excluded):
        return guideline
    year = period.this_year
    size = spm_unit("spm_unit_size", year) - excluded
    group = spm_unit.household("state_group_str", year)
    # Match the annual variable's storage precision before converting to months.
    adjusted = fpg(size, group, year, parameters).astype(np.float32)
    return where(excluded > 0, adjusted / MONTHS_IN_YEAR, guideline)


def countable_sources(spm_unit, period, p):
    """Yield each income source and the people whose amounts count."""
    person = spm_unit.members
    year = period.this_year
    # Restore the K-12 age assumption for missing rows when another
    # person supplies school status. Keep explicit false entries.
    age = person("age", year)
    in_school = where(
        reported(person, "is_in_k12_school", year),
        person("is_in_k12_school", year),
        (age >= 5) & (age <= 17),
    )
    student = (
        in_school
        | person("is_full_time_student", year)
        | person("is_part_time_college_student", year)
        | person("de_poc_has_other_student_enrollment", year)
    )
    minor = person("age_in_month", period) < p.student_earned_income_exclusion.age_limit
    included = minor | ~person("de_poc_is_outside_family", year)
    referred = person("de_poc_dfs_referred_child", period)
    ordinary = person("de_poc_eligible_child", period) & ~referred
    # A mixed household still needs the ordinary child's income test.
    only_referred = spm_unit.any(referred) & ~spm_unit.any(ordinary)
    included = included & ~spm_unit.project(only_referred)
    for source in p.sources:
        if source in p.student_earned_income_exclusion.sources:
            yield source, included & ~(minor & student)
        else:
            yield source, included


def monthly_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.de.dss.poc.income.countable_income
    person = spm_unit.members
    total = np.zeros(person.count, dtype=np.float64)
    for source, included in countable_sources(spm_unit, period, p):
        total += where(included, person(source, period), 0)
    return spm_unit.sum(total)


def entered_values(population, name, period):
    """Recover row-level inputs before Core fills missing cells with defaults."""
    simulation = population.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get(population.entity.plural)
    if not rows or population.count % len(rows):
        return None
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    def read(value):
        # A yearly entry of a monthly variable counts for each month of that year.
        year = period.start.year
        if isinstance(value, dict):
            keys = (str(period), str(year), year)
            return next(
                (value[key] for key in keys if value.get(key) is not None), None
            )
        if default:
            when = to_period(default)
            if YEAR in (when.unit, period.unit):
                return value if when.start.year == year else None
            return value if when == period else None
        return value

    # The input builder stores wages under their pre-response names.
    base = PRE_RESPONSE_INPUTS.get(name)
    values = []
    for row in rows.values():
        value = read(row.get(name))
        if value is None and base:
            value = read(row.get(base))
        values.append(value)
    # Axes repeat the same base population for each point.
    values = values * (population.count // len(rows))
    # The records don't list an array that a script set after the build. It can
    # set wages under their pre-response names, too.
    for stored in (name, base):
        later = stored and later_entry(simulation, stored, period)
        if later:
            array = later[1]
            # An amount that a script read from the simulation and set again has
            # only 32 bits. The entered number stands if it is the same in these.
            values = [
                old if isinstance(old, float) and float(np.float32(old)) == new else new
                for old, new in zip(values, array.tolist())
            ]
            # A default of -0.0 tells a blank from an entered zero. A blank that a
            # script read and set again stays one.
            variable = simulation.get_holder(stored).variable
            if variable.value_type is float and np.signbit(variable.default_value):
                blank = (array == 0) & np.signbit(array)
                values = [None if b else value for b, value in zip(blank, values)]
            return values
    return values


def reported(population, name, period):
    base = PRE_RESPONSE_INPUTS.get(name)
    if not has_input_for_period(population.simulation, name, period) and not (
        base and has_input_for_period(population.simulation, base, period)
    ):
        return np.zeros(population.count, dtype=bool)
    values = entered_values(population, name, period)
    if values is None:
        # Flat inputs and direct array writes cover the whole population.
        return np.ones(population.count, dtype=bool)
    return np.array([value is not None for value in values])


def income_period(person, name, month):
    # SSI is monthly, while earnings and most other sources are annual.
    unit = person.simulation.get_holder(name).variable.definition_period
    return month if unit == MONTH else month.this_year
