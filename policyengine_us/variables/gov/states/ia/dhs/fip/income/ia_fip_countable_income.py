from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    budget_income,
)


class ia_fip_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa FIP countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 19, 22, 26, 29
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=19",
        # PDF pages 86-93, 105-110
        "https://hhs.iowa.gov/media/3970/download#page=86",
    )

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["ia_fip_countable_earned_income", "tanf_gross_unearned_income"],
        )

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip
        disregard = p.income.work_incentive_disregard
        _, unearned = budget_income(spm_unit, period, p, p.payment_standard, disregard)
        return spm_unit("ia_fip_countable_earned_income", period) + unearned
