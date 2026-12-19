from policyengine_us.model_api import *


class wa_eceap_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Washington ECEAP"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.505",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.512",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=110-425-0080",
        # PDF pages 6-7
        "https://lawfilesext.leg.wa.gov/biennium/2023-24/Pdf/Bills/Session%20Laws/House/1945-S.SL.pdf#page=6",
    )

    def formula(person, period, parameters):
        # Evaluate a new application in each month. PAO-38(3) governs
        # continued eligibility after enrollment.
        # The Indian-child pathway under RCW 43.216.505 (income up to 100% SMI
        # for tribal children, entitlement starts 2026-07-01) is not modeled
        # because we don't track tribal enrollment at the moment. is_on_tribal_land
        # is a geographic household flag, not enrollment in a federally recognized
        # tribe, so it is not an acceptable proxy.
        #
        # Head Start coordination: RCW 43.216.505(4) and DCYF ECEAP Performance
        # Standards PAO-37(5) prohibit simultaneous enrollment in ECEAP and
        # Head Start, but we do not subtract head_start receipt here because
        # head_start in PolicyEngine is an imputed state-average value rather
        # than a per-child enrollment signal — subtracting it would understate
        # ECEAP for kids the model probabilistically imputes as taking up
        # Head Start. To avoid double-counting at the aggregate level, wa_eceap
        # is intentionally omitted from household_benefits and
        # household_state_benefits.
        age_eligible = person("wa_eceap_age_eligible", period)
        income_eligible = person("wa_eceap_income_eligible", period)
        categorically_eligible = person("wa_eceap_categorically_eligible", period)
        risk_factor_eligible = person("wa_eceap_risk_factor_eligible", period)
        p = parameters(period).gov.states.wa.dcyf.eceap
        # As with the risk pathway, include children allowed for enrollment
        # when space is available without simulating the allocation of slots.
        if p.basic_food_pathway_in_effect:
            basic_food_eligible = person(
                "wa_eceap_meets_basic_food_requirement", period
            )
        else:
            basic_food_eligible = False
        return age_eligible & (
            income_eligible
            | categorically_eligible
            | risk_factor_eligible
            | basic_food_eligible
        )
