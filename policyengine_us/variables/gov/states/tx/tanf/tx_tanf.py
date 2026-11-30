from policyengine_us.model_api import *


class tx_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-2410-general-policy",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        prefers_ottanf = spm_unit("tx_tanf_prefers_ottanf", period.this_year)
        return where(
            prefers_ottanf,
            spm_unit("tx_ottanf", period),
            spm_unit("tx_regular_tanf", period),
        )
