from policyengine_us.model_api import *


class wa_birth_to_three_eceap_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Washington Birth to Three ECEAP"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.578",
        "https://lawfilesext.leg.wa.gov/biennium/2023-24/Pdf/Bills/Session%20Laws/House/1945-S.SL.pdf#page=9",
    )

    def formula(person, period):
        # Early Head Start coordination: DCYF ECEAP Performance Standards
        # PAO-38(10) prohibit simultaneous enrollment in B-3 ECEAP and Early
        # Head Start, but we do not subtract early_head_start receipt here
        # because early_head_start in PolicyEngine is an imputed state-average
        # value rather than a per-child enrollment signal — subtracting it
        # would understate B-3 ECEAP for kids the model probabilistically
        # imputes as taking up Early Head Start. To avoid double-counting
        # at the aggregate level, wa_birth_to_three_eceap is intentionally
        # omitted from household_benefits and household_state_benefits.
        age_eligible = person("wa_birth_to_three_eceap_age_eligible", period)
        income_eligible = person("wa_birth_to_three_eceap_income_eligible", period)
        basic_food_eligible = person("wa_eceap_meets_basic_food_requirement", period)
        return age_eligible & (income_eligible | basic_food_eligible)
