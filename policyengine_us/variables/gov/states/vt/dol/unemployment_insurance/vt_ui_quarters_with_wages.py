from policyengine_us.model_api import *


class vt_ui_quarters_with_wages(Variable):
    value_type = int
    entity = Person
    label = "Vermont UI number of base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VT

    # Direct input: PolicyEngine cannot derive this claim-level figure from annual data.
