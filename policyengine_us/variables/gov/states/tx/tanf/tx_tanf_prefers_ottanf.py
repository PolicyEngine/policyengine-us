from policyengine_us.model_api import *


class tx_tanf_prefers_ottanf(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas One-Time TANF is selected for the year"
    definition_period = YEAR
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-2410-general-policy",
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-2450-issuing-benefits",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        return spm_unit("tx_ottanf_grant_month", period) > 0
