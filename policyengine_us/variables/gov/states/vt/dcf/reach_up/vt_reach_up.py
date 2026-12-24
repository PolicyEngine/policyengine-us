from policyengine_us.model_api import *


def _apply_minimum(spm_unit, period, benefit, minimum):
    # Rule 2242(b) exempts parent share recipients from withholding.
    parent_share = spm_unit("vt_reach_up_receives_parent_share", period)
    return where(parent_share | (benefit >= minimum), benefit, 0)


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

    def formula_2019_06_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.vt.dcf.reach_up
        benefit = vt_reach_up.formula(spm_unit, period, parameters)
        return _apply_minimum(spm_unit, period, benefit, p.minimum_grant)

    def formula_2020_02_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.vt.dcf.reach_up
        standard = spm_unit("vt_reach_up_payment_standard", period)
        income = spm_unit("vt_reach_up_countable_income", period)
        # Subtract in float64. Each stored input can be off by half its
        # float32 spacing, even when their true difference is integral.
        benefit = standard.astype(np.float64) - max_(income, 0)
        error = (np.spacing(standard) + np.spacing(max_(income, 0))) / 2
        whole_dollars = max_(np.floor(benefit + error), 0)
        return _apply_minimum(spm_unit, period, whole_dollars, p.minimum_grant)
