from policyengine_us.model_api import *


class ia_ui_gross_weekly_earnings(Variable):
    value_type = float
    entity = Person
    label = "Iowa UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IA
    documentation = "Direct input that PolicyEngine cannot derive from annual data."
