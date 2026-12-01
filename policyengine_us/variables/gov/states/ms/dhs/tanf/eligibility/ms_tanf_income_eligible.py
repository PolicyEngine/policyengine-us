import numpy as np

from policyengine_us.model_api import *


class ms_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF income eligibility"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        # PDF pages 445, 469, 969
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=445",
        # PDF pages 444, 887
        "https://www.mdhs.ms.gov/wp-content/uploads/2019/07/TANF-Manual-Revised_7.19.pdf#page=444",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf
        gross_income = add(
            spm_unit,
            period,
            ["ms_tanf_gross_earned_income", "ms_tanf_gross_unearned_income"],
        )
        net_income = spm_unit("ms_tanf_countable_income", period)
        need = spm_unit("ms_tanf_need_standard", period)
        gross_limit = np.floor(need * p.income.gross_income_limit_rate)
        return (
            (need > 0)
            & (np.round(gross_income, 2) <= gross_limit)
            & (np.round(net_income, 2) <= need)
        )
