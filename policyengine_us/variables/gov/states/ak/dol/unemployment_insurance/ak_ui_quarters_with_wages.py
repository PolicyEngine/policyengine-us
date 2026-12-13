from policyengine_us.model_api import *


class ak_ui_quarters_with_wages(Variable):
    """Count of paid quarters from the Alaska monetary determination.

    Use the same quarters as the high-quarter input. Count a quarter with
    combined wages under 8 AAC 85.075(b)(5) once. PolicyEngine cannot derive
    this input from annual data.
    """

    value_type = int
    entity = Person
    label = "Alaska UI base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AK
