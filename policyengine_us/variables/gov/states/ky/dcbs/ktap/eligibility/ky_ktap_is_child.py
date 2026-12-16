from policyengine_us.model_api import *


class ky_ktap_is_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Kentucky K-TAP definition of a child in the home"
    definition_period = MONTH
    reference = (
        # PDF pages 1 and 4
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=1",
        # PDF pages 1-2
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13743/document.engrossed.pdf#page=1",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        age = person("monthly_age", period)
        student = person("ky_ktap_is_full_time_secondary_student", period)
        graduate = person("ky_ktap_has_high_school_diploma", period)
        p = parameters(period).gov
        limit = p.hhs.tanf.cash.eligibility.age_limit
        former_limit = p.states.ky.dcbs.ktap.eligibility.former_non_student_age_limit
        return (
            (age < former_limit)
            | ((age < limit.student) & student)
            | ((age < limit.non_student) & graduate)
        )

    def formula_2023_03_16(person, period, parameters):
        age = person("monthly_age", period)
        student = person("ky_ktap_is_full_time_secondary_student", period)
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        return age < where(student, p.student, p.non_student)
