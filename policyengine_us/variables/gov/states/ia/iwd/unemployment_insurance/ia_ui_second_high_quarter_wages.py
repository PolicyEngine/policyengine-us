from policyengine_us.model_api import *


class ia_ui_second_high_quarter_wages(Variable):
    value_type = float
    entity = Person
    label = "Iowa UI second-highest-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IA
    documentation = "Direct input that PolicyEngine cannot derive from annual data."
