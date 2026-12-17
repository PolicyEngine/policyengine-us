from policyengine_us.model_api import *


class vt_ui_subsequent_wages(Variable):
    value_type = float
    entity = Person
    label = (
        "Vermont UI wages earned after the beginning of the most recent benefit year"
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VT

    # Direct input: PolicyEngine cannot derive this claim-level figure from annual data.
