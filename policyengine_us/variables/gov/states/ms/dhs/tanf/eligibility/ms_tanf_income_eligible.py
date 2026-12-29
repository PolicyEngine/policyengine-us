from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._storage_error import (
    drop_cents,
    is_at_most,
)


class ms_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF income eligibility"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        # PDF pages 263, 445, 469, 474-476, 969
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=445",
        # PDF pages 444, 887
        "https://www.mdhs.ms.gov/wp-content/uploads/2019/07/TANF-Manual-Revised_7.19.pdf#page=444",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf
        gross_income = add(
            spm_unit,
            period,
            [
                "ms_tanf_gross_earned_income",
                "ms_tanf_gross_unearned_income",
                "ms_tanf_stepparent_income",
            ],
        )
        net_income = spm_unit("ms_tanf_countable_income", period)
        need = spm_unit("ms_tanf_need_standard", period)
        gross_limit = drop_cents(need * p.income.gross_income_limit_rate, need)
        return (
            (need > 0)
            & is_at_most(gross_income, gross_limit)
            & is_at_most(net_income, need)
        )
