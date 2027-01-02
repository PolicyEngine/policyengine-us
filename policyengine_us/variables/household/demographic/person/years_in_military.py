from policyengine_us.model_api import *


class years_in_military(Variable):
    value_type = int
    entity = Person
    label = "Years served in military"
    documentation = (
        "Years of service in the uniformed services. For a person with "
        "military_retirement_pay, 0 means that the years weren't entered."
    )
    definition_period = YEAR
