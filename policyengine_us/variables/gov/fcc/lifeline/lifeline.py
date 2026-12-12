from policyengine_us.model_api import *


class lifeline(Variable):
    value_type = float
    entity = SPMUnit
    label = "Lifeline"
    documentation = "Amount of Lifeline phone and broadband benefit"
    definition_period = YEAR
    unit = USD
    defined_for = "is_lifeline_eligible"
    reference = "https://www.law.cornell.edu/cfr/text/47/54.403"

    def formula(spm_unit, period, parameters):
        # NB: Only one Lifeline benefit is available per SPM unit, per:
        # https://www.law.cornell.edu/cfr/text/47/54.409#c
        p = parameters(period).gov
        state_maximum = 0
        household = spm_unit.household
        is_rural_tribal = and_(household, period, ["is_rural", "is_on_tribal_land"])
        state_code = household("state_code_str", period)

        # Check for state-specific Lifeline programs
        STATES_WITH_LIFELINE = ["ca", "or"]
        for state in STATES_WITH_LIFELINE:
            state_params = p.states[state].fcc.lifeline
            if hasattr(state_params, "in_effect") and state_params.in_effect:
                state_maximum = where(
                    state_code == state.upper(),
                    state_params.max_amount,
                    state_maximum,
                )

        tribal_supplement = (
            is_rural_tribal * p.fcc.lifeline.amount.rural_tribal_supplement
        )
        max_amount = 0
        for month in period.get_subperiods(MONTH):
            federal_base = spm_unit("lifeline_federal_base_amount", month)
            base_amount = where(state_maximum > 0, state_maximum, federal_base)
            max_amount = (
                max_amount + base_amount + (federal_base > 0) * tribal_supplement
            )

        tx_supplement = spm_unit("tx_lifeline_supplement", period.first_month)
        ks_supplement = spm_unit("ks_lifeline_supplement", period.first_month)
        phone_cost = spm_unit("phone_cost", period)
        ks_supplement_amount = min_(phone_cost, ks_supplement * MONTHS_IN_YEAR)
        max_amount = max_amount + tx_supplement * MONTHS_IN_YEAR + ks_supplement_amount
        service = spm_unit("lifeline_service_type", period)
        standalone_voice = service == service.possible_values.STANDALONE_VOICE
        broadband_cost = spm_unit("broadband_cost", period)
        supported_cost = phone_cost + where(standalone_voice, 0, broadband_cost)
        return min_(supported_cost, max_amount)
