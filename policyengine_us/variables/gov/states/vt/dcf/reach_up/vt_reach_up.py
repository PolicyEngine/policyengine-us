from policyengine_us.model_api import *


class vt_reach_up(Variable):
    value_type = float
    entity = SPMUnit
    label = "Vermont Reach Up (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://legislature.vermont.gov/statutes/fullchapter/33/011",
        # PDF pages 56-57, Rule 2242.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=56",
        # PDF pages 1, 43, 47.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules-Adopted/B20-02.pdf#page=43",
    )
    defined_for = "vt_reach_up_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("vt_reach_up_payment_standard", period)
        countable_income = spm_unit("vt_reach_up_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_2020_02_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.vt.dcf.reach_up
        benefit = vt_reach_up.formula(spm_unit, period, parameters)
        # Round to cents first so float32 error cannot reduce a whole-dollar grant.
        whole_dollar_benefit = np.floor(np.round(benefit, 2))
        return where(whole_dollar_benefit >= p.minimum_grant, whole_dollar_benefit, 0)
