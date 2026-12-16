from policyengine_us.model_api import *


class sd_tanf_meets_child_dependency_conditions(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets South Dakota TANF parental-support conditions for a dependent child"
    documentation = (
        "True when the child lacks parental support or care due to a parent's "
        "death, continued absence, or incapacity, or is a child of unemployed "
        "parents living with them in the home they maintain."
    )
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html"

    def formula(person, period, parameters):
        return False
