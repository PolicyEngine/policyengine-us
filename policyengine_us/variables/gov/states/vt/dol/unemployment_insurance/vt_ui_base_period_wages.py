from policyengine_us.model_api import *


class vt_ui_base_period_wages(Variable):
    value_type = float
    entity = Person
    label = "Vermont UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VT

    # Direct input: PolicyEngine cannot derive this claim-level figure from annual data.
