from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    choose_count,
    gross_income,
)


class ia_fip_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa FIP gross income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 19-20, 26
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=19",
        # PDF pages 106-107
        "https://hhs.iowa.gov/media/3970/download#page=106",
    )

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            [
                "ia_fip_nonexempt_earned_income",
                "tanf_gross_unearned_income",
            ],
        )

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip
        count = [spm_unit, period, p]
        return choose_count(
            spm_unit,
            period,
            entered=[gross_income(*count, True)],
            past_due=[gross_income(*count, False)],
            current=[gross_income(*count, False, p.income.child_support_exemption)],
        )[0]
