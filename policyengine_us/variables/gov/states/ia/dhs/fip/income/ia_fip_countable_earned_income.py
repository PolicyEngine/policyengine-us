from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import share_of
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    budget_income,
)


class ia_fip_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa FIP countable earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=19"
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.income
        gross_earned = spm_unit("ia_fip_nonexempt_earned_income", period)
        earned_income_after_deduction = gross_earned * (1 - p.earned_income_deduction)
        return earned_income_after_deduction * (1 - p.work_incentive_disregard)

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip
        disregard = p.income.work_incentive_disregard
        earned, _ = budget_income(spm_unit, period, p, p.payment_standard, disregard)
        return earned - share_of(earned, disregard)
