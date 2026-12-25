from policyengine_us.model_api import *


class ma_eaedc_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Massachusetts EAEDC based on income"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-285"

    def formula(spm_unit, period, parameters):
        return spm_unit("ma_eaedc_income_test_balance", period) >= 0
