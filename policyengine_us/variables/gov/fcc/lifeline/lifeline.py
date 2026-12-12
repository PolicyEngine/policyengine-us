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
        household = spm_unit.household
        rural_tribal = and_(household, period, ["is_rural", "is_on_tribal_land"])
        state = household("state_code_str", period)
        service = spm_unit("lifeline_service_type", period)
        includes_phone = service != service.possible_values.QUALIFYING_BROADBAND
        amount = 0
        for month in period.get_subperiods(MONTH):
            p = parameters(month).gov
            federal = spm_unit("lifeline_federal_base_amount", month)
            base = federal
            for state_name in ("ca", "or"):
                program = p.states[state_name].fcc.lifeline
                if program.in_effect:
                    base = where(state == state_name.upper(), program.max_amount, base)
            tribal = (
                rural_tribal
                * (federal > 0)
                * p.fcc.lifeline.amount.rural_tribal_supplement
            )
            phone = spm_unit("phone_cost", month)
            ks = min_(phone, spm_unit("ks_lifeline_supplement", month))
            tx = spm_unit("tx_lifeline_supplement", month)
            maximum = base + tribal + includes_phone * (ks + tx)
            charge = spm_unit("lifeline_supported_service_cost", month)
            amount = amount + min_(max_(charge, 0), maximum)
        return amount
