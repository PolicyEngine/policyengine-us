from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.income.ne_adc_countable_income import (
    _unit_unearned_income,
)


class ne_adc_calculated_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC calculated grant before issuance"
    unit = USD
    definition_period = MONTH
    reference = "https://dhhs.ne.gov/Documents/Title-468-Complete.pdf#page=112"
    defined_for = "ne_adc_eligible"

    def formula(spm_unit, period, parameters):
        return _grant_after_unearned_income(spm_unit, period)

    def formula_2015_07_01(spm_unit, period, parameters):
        grant = _grant_after_unearned_income(spm_unit, period)
        need_standard = spm_unit("ne_adc_need_standard", period)
        nearest_dollar = np.rint(grant)
        # Subtracting budget amounts can leave an exact dollar just below
        # its boundary. Allow two float32 steps at the scale of the budget.
        tolerance = 2 * np.spacing(max_(need_standard, grant).astype(np.float32))
        return where(
            (nearest_dollar > 0) & (abs(grant - nearest_dollar) <= tolerance),
            nearest_dollar,
            grant,
        )


def _grant_after_unearned_income(spm_unit, period):
    maximum_benefit = spm_unit("ne_adc_maximum_benefit", period)
    unearned = _unit_unearned_income(spm_unit, period)
    return min_(max_(maximum_benefit - unearned, 0), maximum_benefit)
