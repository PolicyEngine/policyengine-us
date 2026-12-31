from policyengine_us.model_api import *


class ma_eaedc_if_claimed(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC benefit amount if claimed"
    unit = USD
    definition_period = MONTH
    defined_for = "ma_eaedc_eligible"
    reference = "https://www.law.cornell.edu/regulations/massachusetts/department-106-CMR/title-106-CMR-701.000"

    def formula(spm_unit, period, parameters):
        return spm_unit("ma_eaedc_income_test_balance", period)
