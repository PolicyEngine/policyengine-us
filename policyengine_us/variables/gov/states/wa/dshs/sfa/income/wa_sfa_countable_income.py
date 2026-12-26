from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_countable_earned_income import (
    get_wa_countable_earned_income,
)


class wa_sfa_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington State Family Assistance countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0165",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0070",
    )

    def formula(spm_unit, period, parameters):
        # SFA counts what TANF counts, less the earnings of 19-20 year old
        # students that only SFA excludes.
        tanf_countable = spm_unit("wa_tanf_countable_income", period)
        person = spm_unit.members
        sfa_exempt = person("wa_sfa_student_earnings_exempt", period)
        tanf_exempt = person("wa_tanf_student_earnings_exempt", period)
        excludes_more = spm_unit.any(sfa_exempt & ~tanf_exempt)
        if not excludes_more.any():
            return tanf_countable
        tanf_earned = spm_unit("wa_tanf_countable_earned_income", period)
        sfa_earned = get_wa_countable_earned_income(
            spm_unit, period, parameters, sfa_exempt
        )
        return tanf_countable - where(excludes_more, tanf_earned - sfa_earned, 0)
