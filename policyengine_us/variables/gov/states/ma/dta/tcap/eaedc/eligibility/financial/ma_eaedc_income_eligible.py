from policyengine_us.model_api import *


class ma_eaedc_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Massachusetts EAEDC based on income"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=47"
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("ma_eaedc_income_test_balance", period) >= 0
