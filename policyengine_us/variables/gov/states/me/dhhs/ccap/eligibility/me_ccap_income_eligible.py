from policyengine_us.model_api import *


def _within_income_limit(spm_unit, period, rate):
    income = spm_unit("me_ccap_countable_income", period)
    limit = spm_unit("me_ccap_smi", period) * rate
    # Allow only floating-point noise from size adjustment and division by 12.
    return (income <= limit) | np.isclose(income, limit, rtol=1e-15, atol=0)


class me_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income eligible for Maine CCAP"
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=12",
        "https://legislature.maine.gov/doc/11515#page=126",
    )

    def formula_2024_01_01(spm_unit, period, parameters):
        # Maine used the federal CCDF ceiling until the July expansion.
        rate = parameters(period).gov.hhs.ccdf.income_limit_smi
        return _within_income_limit(spm_unit, period, rate)

    def formula_2024_07_01(spm_unit, period, parameters):
        rate = parameters(period).gov.states.me.dhhs.ccap.income.smi_limit
        return _within_income_limit(spm_unit, period, rate)
