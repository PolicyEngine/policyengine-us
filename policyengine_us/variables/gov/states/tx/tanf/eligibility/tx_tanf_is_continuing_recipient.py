from policyengine_us.model_api import *


class tx_tanf_is_continuing_recipient(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Uses Texas TANF continuing recipient income rules"
    definition_period = MONTH
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits"
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        return spm_unit("is_tanf_enrolled", period)

    def formula_2026_10_01(spm_unit, period, parameters):
        is_recipient = spm_unit("is_tanf_enrolled", period)
        for months_ago in range(1, 5):
            month = period.offset(-months_ago)
            is_recipient = (
                is_recipient
                | spm_unit("is_tanf_enrolled", month)
                | spm_unit("receives_tanf", month)
            )
        return is_recipient
