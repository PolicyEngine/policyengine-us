from policyengine_us.model_api import *


class ia_ui_quarters_with_wages(Variable):
    value_type = int
    entity = Person
    label = "Iowa UI base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IA
    documentation = "Direct input that PolicyEngine cannot derive from annual data."
