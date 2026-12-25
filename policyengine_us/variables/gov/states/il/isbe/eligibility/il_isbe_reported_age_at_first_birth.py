from policyengine_us.model_api import *


class il_isbe_reported_age_at_first_birth(Variable):
    value_type = float
    entity = Person
    label = "Reported age in years at first birth for Illinois early childhood programs"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Age reported in the parent interview. A negative value means no response."
    )
    reference = (
        "https://www.isbe.net/Documents/PI-sample-parent-interview-form.pdf#page=4"
    )
    defined_for = StateCode.IL
