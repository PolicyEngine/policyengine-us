from policyengine_us.model_api import *


class hud_annual_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "HUD annual income"
    unit = USD
    documentation = "Annual income for HUD programs"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-24/section-5.609"
    adds = ["hud_countable_earned_income", "hud_countable_unearned_income"]
