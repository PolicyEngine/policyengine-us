from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class ok_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets the Oklahoma TANF dependent child age requirement"
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2024-perms/24-10%20tanf%20circulation.pdf#page=47"
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        year = period.this_year
        age_limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        requirement = "ok_tanf_child_meets_school_requirement"
        # Secondary enrollment stands in for full-time attendance only
        # when this pupil did not report otherwise (OAC 340:10-5-1(a)(2)).
        full_time = person("is_full_time_student", year) | ~reported(
            person, "is_full_time_student", year
        )
        student = where(
            reported(person, requirement, period),
            person(requirement, period),
            person("is_in_secondary_school", year) & full_time,
        )
        age_limit = where(student, age_limits.student, age_limits.non_student)
        age = person("age", year)
        birth_month = person("ok_tanf_birth_month", year)
        birth_year = person("birth_year", year)
        birth_year = where(birth_year > 0, birth_year, year.start.year - age)
        age_months = (
            12 * (period.start.year - birth_year) + period.start.month - birth_month
        )
        return where(
            (birth_month >= 1) & (birth_month <= 12),
            (age_months >= 0) & (age_months <= age_limit * 12),
            age < age_limit,
        )
