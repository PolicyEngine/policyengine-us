from policyengine_us.model_api import *


class ar_tea_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arkansas TEA eligible"
    definition_period = MONTH
    reference = (
        # 20 CAR §§ 502-402 and 502-403, PDF pages 58-62.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=58",
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=43",
    )
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        # Age, relationship, SSI and immigration status are tested child by child.
        has_child = spm_unit.any(spm_unit.members("ar_tea_qualifying_child", period))
        return (
            has_child
            & spm_unit("ar_tea_income_eligible", period)
            & spm_unit("ar_tea_resources_eligible", period)
        )
