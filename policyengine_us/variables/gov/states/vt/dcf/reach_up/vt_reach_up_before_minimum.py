from policyengine_us.model_api import *


def _grant_and_error(spm_unit, period):
    standard = spm_unit("vt_reach_up_payment_standard", period)
    income = max_(spm_unit("vt_reach_up_countable_income", period), 0)
    # Allow a full step for the computed product and half for stored income.
    error = np.spacing(standard) + np.spacing(income) / 2
    return standard.astype(np.float64) - income, min_(error, 0.005)


class vt_reach_up_before_minimum(Variable):
    value_type = float
    entity = SPMUnit
    label = "Vermont Reach Up grant before the payment minimum"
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
        benefit, error = _grant_and_error(spm_unit, period)
        # Restore an exact minimum without rounding other awards.
        at_minimum = abs(benefit - p.minimum_grant) <= error
        return where(at_minimum, p.minimum_grant, max_(benefit, 0))

    def formula_2020_02_01(spm_unit, period, parameters):
        benefit, error = _grant_and_error(spm_unit, period)
        return max_(np.floor(benefit + error), 0)
