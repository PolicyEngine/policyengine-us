from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ktap.eligibility.ky_ktap_has_left_school import (
    left_school,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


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
        age = each_age_in_month(person, period)
        student = person("ky_ktap_is_full_time_secondary_student", period)
        # A child of 16 or 17 had to attend school or be a graduate. Nobody
        # needs to report attendance, as most children of that age attend.
        graduate = person("ky_ktap_has_high_school_diploma", period)
        dropped_out = left_school(person, period) & ~graduate
        p = parameters(period).gov.states.ky.dcbs.ktap.eligibility
        return (
            (age < p.former_non_student_age_limit)
            | ((age < p.student_age_limit) & student)
            | ((age < p.graduate_age_limit) & ~dropped_out)
        )

    # Monthly periods use the law at the first of the month. April is the
    # first modeled month, pending confirmation of DCBS treatment in March.
    def formula_2023_03_16(person, period, parameters):
        age = each_age_in_month(person, period)
        student = person("ky_ktap_is_full_time_secondary_student", period)
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        return age < where(student, p.student, p.non_student)
