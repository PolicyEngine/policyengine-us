from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_countable_unearned_income import (
    _annual_unearned_cents,
    _cents,
)


def _grant(spm_unit, period, parameters):
    # Compare annual cents scaled by 1,000 so both the reduction factor
    # and a year's income divided across twelve months stay exact.
    simulation = spm_unit.simulation
    if has_input_for_period(simulation, "vt_reach_up_payment_standard", period):
        standard = _cents(spm_unit("vt_reach_up_payment_standard", period)) * 1_000
    else:
        p = parameters(period).gov.states.vt.dcf.reach_up.allowance
        needs = (
            _cents(spm_unit("vt_reach_up_basic_needs_allowance", period))
            + _cents(spm_unit("vt_reach_up_housing_allowance", period))
            + _cents(spm_unit("vt_reach_up_special_housing_allowance", period))
        )
        standard = needs * (p.ratable_reduction * 1_000)

    if has_input_for_period(simulation, "vt_reach_up_countable_income", period):
        income = (
            _cents(spm_unit("vt_reach_up_countable_income", period)) * MONTHS_IN_YEAR
        )
    else:
        earned = _cents(spm_unit("vt_reach_up_countable_earned_income", period))
        if has_input_for_period(
            simulation, "vt_reach_up_countable_unearned_income", period
        ):
            unearned = (
                _cents(spm_unit("vt_reach_up_countable_unearned_income", period))
                * MONTHS_IN_YEAR
            )
        else:
            unearned = _annual_unearned_cents(spm_unit, period, parameters)
        income = earned * MONTHS_IN_YEAR + unearned
    grant = standard * MONTHS_IN_YEAR - max_(income, 0) * 1_000
    return max_(grant, 0) / (100 * 1_000 * MONTHS_IN_YEAR)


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
        return _grant(spm_unit, period, parameters)

    def formula_2020_02_01(spm_unit, period, parameters):
        return np.floor(_grant(spm_unit, period, parameters))
