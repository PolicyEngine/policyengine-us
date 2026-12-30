from policyengine_us.model_api import *


class is_hip_eligible_adult(Variable):
    value_type = bool
    entity = Person
    label = "Indiana HIP-eligible adult"
    definition_period = YEAR
    documentation = (
        "Indiana adult aged 19 through 64 who qualifies for the Medicaid "
        "expansion adult group and takes up Medicaid. Before 2015, when "
        "there were no contributions, only age counts."
    )
    defined_for = StateCode.IN

    def formula(person, period, parameters):
        age = person("age", period)
        return (age >= 19) & (age < 65)

    def formula_2015(person, period, parameters):
        age = person("age", period)
        eligible = person("is_adult_for_medicaid", period)
        takes_up = person("takes_up_medicaid_if_eligible", period)
        return (age >= 19) & (age < 65) & eligible & takes_up
