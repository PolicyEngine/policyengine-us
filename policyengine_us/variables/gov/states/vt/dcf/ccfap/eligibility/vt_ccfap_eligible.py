from policyengine_us.model_api import *


class vt_ccfap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Eligible for Vermont CCFAP"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=6",
        "https://legislature.vermont.gov/statutes/section/33/035/03512",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1105-Asset-Limit.pdf#page=2",
    )

    def formula(spm_unit, period):
        person = spm_unit.members
        eligible_child = person("vt_ccfap_eligible_child", period)
        asset_eligible = person("vt_ccfap_asset_eligible_child", period)
        has_eligible_child = spm_unit.any(eligible_child & asset_eligible)
        income_eligible = spm_unit("vt_ccfap_income_eligible", period)
        activity_eligible = spm_unit("vt_ccfap_meets_activity_test", period)
        categorically_exempt = spm_unit("vt_ccfap_categorically_exempt", period)

        return (
            has_eligible_child
            & (activity_eligible | categorically_exempt)
            & (income_eligible | categorically_exempt)
        )
