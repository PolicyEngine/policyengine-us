from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.al.dhs.tanf.income._deeming import (
    income_for_unit,
)


class al_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alabama TANF countable income"
    definition_period = MONTH
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=23"
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        unearned = spm_unit.members("tanf_gross_unearned_income", period)
        return spm_unit("al_tanf_countable_earned_income", period) + income_for_unit(
            spm_unit, period, unearned
        )
