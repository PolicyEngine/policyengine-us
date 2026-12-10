from policyengine_us.model_api import *


class ia_ui_spouse_gross_weekly_wages(Variable):
    value_type = float
    entity = Person
    label = "Iowa UI claimant spouse gross weekly wages before the claim"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IA
    documentation = "Direct input that PolicyEngine cannot derive from annual data."
    reference = ("https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",)
