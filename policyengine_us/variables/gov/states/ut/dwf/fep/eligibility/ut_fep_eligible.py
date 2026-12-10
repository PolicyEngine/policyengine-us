from policyengine_us.model_api import *


class ut_fep_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah Family Employment Program"
    definition_period = MONTH
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter3/C35A-3-P3_1800010118000101.pdf#page=1",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=212",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("ut_fep_demographic_eligible", period)
        income_eligible = spm_unit("ut_fep_income_eligible", period)
        resource_eligible = spm_unit("ut_fep_resources_eligible", period)
        countable_income = spm_unit("ut_fep_countable_income", period)
        payment_standard = spm_unit("ut_fep_payment_standard", period)
        return (
            demographic_eligible
            & income_eligible
            & resource_eligible
            & (countable_income <= payment_standard)
        )
