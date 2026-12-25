from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_reported_annual_income_cents import (
    nh_ccap_reported_annual_income_cents,
)


def annual_sources(person, sources, year):
    # Recover cents only when no adjacent cent has the same stored value.
    total = np.zeros(person.count, dtype=np.float64)
    ambiguous = np.zeros(person.count, dtype=bool)
    for source in sources:
        raw = person(source, year)
        wide = raw.astype(np.float64)
        cents = np.round(wide, 2)
        shared = ((cents - 0.01).astype(raw.dtype) == raw) | (
            (cents + 0.01).astype(raw.dtype) == raw
        )
        recoverable = (cents.astype(raw.dtype) == raw) & ~shared
        total = total + where(recoverable, cents, wide)
        ambiguous = ambiguous | shared
    return total, ambiguous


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
    earned, earned_shared = annual_sources(person, p.earned_sources, year)
    unearned, unearned_shared = annual_sources(person, p.sources, year)
    annual = spm_unit.sum(unearned + where(dependent_student, 0, earned))
    ambiguous = spm_unit.any(unearned_shared | (earned_shared & ~dependent_student))
    cents = spm_unit("nh_ccap_reported_annual_income_cents", year)
    reported = cents != nh_ccap_reported_annual_income_cents.default_value
    return where(reported, cents / 100, annual), reported | ~ambiguous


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

    def formula_2024(spm_unit, period, parameters):
        annual, _ = annual_countable_income(spm_unit, period, parameters)
        return annual / MONTHS_IN_YEAR
