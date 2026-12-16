from policyengine_us.model_api import *


class al_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alabama TANF payment standard"
    definition_period = MONTH
    reference = (
        # Rule 660-2-2-.36, PDF pages 27–28.
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=27",
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=23",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.al.dhs.tanf
        unit_size = spm_unit("spm_unit_size", period.this_year)
        has_eligible_status = spm_unit.members(
            "al_tanf_immigration_status_eligible", period
        )
        eligible_size = unit_size - spm_unit.sum(~has_eligible_status).astype(int)
        table_size = np.clip(eligible_size, 1, p.max_unit_size)
        return where(eligible_size > 0, p.payment_standard[table_size], 0)
