from policyengine_us.model_api import *


class vt_ui_second_high_quarter_wages(Variable):
    value_type = float
    entity = Person
    label = "Vermont UI second-highest quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VT

    # Direct input: PolicyEngine cannot derive this claim-level figure from annual data.
