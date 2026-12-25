from policyengine_us.model_api import *


class tx_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-1350-calculating-household-income",
    )
    defined_for = StateCode.TX

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        earned = spm_unit("tx_tanf_countable_earned_income", period)
        unearned = spm_unit("tx_tanf_countable_unearned_income", period)
        # Drop only the residue of 64-bit arithmetic, so that $330 is $330. The
        # 90% deduction can leave a tenth of a cent a year, or $0.00008 a month.
        return np.round(earned + unearned, 10)
