from policyengine_us.model_api import *


class al_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Alabama TANF eligibility"
    definition_period = MONTH
    reference = (
        # Ala. Admin. Code rr. 660-2-2-.15, .17, .20, and .36, PDF pages 13–15, 18, 27–28.
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=13",
        "https://dhr.alabama.gov/wp-content/uploads/2023/10/DHR-FAD-595-Oct.23.pdf#page=1",
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=2",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        return spm_unit.any(
            spm_unit.members("al_tanf_eligible_child", period)
        ) & spm_unit("al_tanf_income_eligible", period)
