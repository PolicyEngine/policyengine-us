from policyengine_us.model_api import *


class tx_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets Texas TANF income test"
    definition_period = MONTH
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits"
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        is_continuing_recipient = spm_unit("tx_tanf_is_continuing_recipient", period)
        passes_budgetary = spm_unit("tx_tanf_budgetary_needs_test", period)
        passes_recognizable = spm_unit("tx_tanf_recognizable_needs_test", period)

        return passes_recognizable & (is_continuing_recipient | passes_budgetary)
