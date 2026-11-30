from policyengine_us.model_api import *


class co_tanf_is_older_dependent_student(Variable):
    value_type = bool
    entity = Person
    label = "Colorado TANF dependent student at or above the usual child age limit"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=7731#page=4",
        "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=6",
    )

    def formula_2018_09_01(person, period, parameters):
        p = parameters(period).gov.states.co.cdhs.tanf
        age = person("age", period)
        adult = person("is_adult", period)
        secondary = person("is_in_secondary_school", period)
        full_time = person("is_full_time_student", period)
        # Assume full-time secondary students will finish before the age limit.
        return adult & (age < p.dependent_student_age_limit) & secondary & full_time
