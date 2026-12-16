from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    income_meets_limits,
)


class wa_sfa_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington State Family Assistance income eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0035",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0162",
    )

    def formula(spm_unit, period, parameters):
        gross_earned = spm_unit("wa_sfa_gross_earned_income", period)
        tanf_gross = spm_unit("wa_tanf_gross_earned_income", period)
        countable_income = spm_unit("wa_sfa_countable_income", period)
        tanf_countable = spm_unit("wa_tanf_countable_income", period)
        same_income = (gross_earned == tanf_gross) & (
            countable_income == tanf_countable
        )
        return where(
            same_income,
            spm_unit("wa_tanf_income_eligible", period),
            income_meets_limits(
                spm_unit, period, parameters, gross_earned, countable_income
            ),
        )
