from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.tools.own_entries import entered_values as entered_values, reported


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


def income_period(person, name, month):
    # SSI is monthly, while earnings and most other sources are annual.
    unit = person.simulation.get_holder(name).variable.definition_period
    return month if unit == MONTH else month.this_year
