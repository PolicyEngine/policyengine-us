from policyengine_us.model_api import *


class tx_tanf_prefers_ottanf(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas One-Time TANF pays more than regular TANF over the year"
    definition_period = YEAR
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-2410-general-policy",
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-2450-issuing-benefits",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        # Compare the regular grants and the monthly equivalents of One-Time TANF
        # over the whole calendar year so every month uses the same option.
        regular_tanf = add(spm_unit, period, ["tx_regular_tanf"])
        ottanf = add(spm_unit, period, ["tx_ottanf"])
        return ottanf > regular_tanf
