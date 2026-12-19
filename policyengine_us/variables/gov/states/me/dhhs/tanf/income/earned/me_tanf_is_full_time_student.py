from policyengine_us.model_api import *


class me_tanf_is_full_time_student(Variable):
    value_type = bool
    entity = Person
    label = "Full-time student for Maine TANF"
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=8",
    )

    def formula(person, period, parameters):
        simulation = person.simulation
        if has_input_for_period(simulation, "is_full_time_student", period):
            return person("is_full_time_student", period)

        # The usual K-12 formula infers enrollment solely from age.
        reported_k12 = has_input_for_period(simulation, "is_in_k12_school", period)
        # Full-time college enrollment does not establish full-time secondary enrollment.
        college_age_limit = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        full_time_college = person("is_full_time_college_student", period) & (
            person("age", period) < college_age_limit
        )
        return full_time_college | (reported_k12 & person("is_in_k12_school", period))
