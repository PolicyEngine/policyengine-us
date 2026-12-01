from policyengine_us.model_api import *


def _monthly_income_and_limit(spm_unit, period, parameters):
    p = parameters(period).gov.states.me.dhhs.ccap.income
    countable_income = spm_unit("me_ccap_countable_income", period)
    monthly_smi = spm_unit("me_ccap_smi", period)
    return countable_income, monthly_smi * p.smi_limit


class me_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income eligible for Maine CCAP"
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=12",
        "https://web.legis.maine.gov/doc/11515#page=126",
    )

    def formula(spm_unit, period, parameters):
        countable_income, income_limit = _monthly_income_and_limit(
            spm_unit, period, parameters
        )
        return countable_income <= income_limit

    def formula_2024_07_01(spm_unit, period, parameters):
        countable_income, income_limit = _monthly_income_and_limit(
            spm_unit, period, parameters
        )
        # An exact half-cent can fall on adjacent float32 values.
        adjacent_limit = np.nextafter(income_limit, np.inf)
        return (np.round(countable_income, 2) <= np.round(income_limit, 2)) | (
            countable_income <= adjacent_limit
        )
