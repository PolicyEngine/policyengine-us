from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import share_of
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    stepparent_budget,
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
        person = spm_unit.members
        unearned = spm_unit.sum(
            person("ia_fip_income_included", period)
            * person("ia_fip_nonexempt_unearned_income_person", period)
        )
        # A stepparent's income counts after the stepparent's own deductions,
        # which include the work disregard only once the family receives FIP.
        step_earned, step_unearned, _ = stepparent_budget(person, period, p)
        disregard = p.income.work_incentive_disregard * spm_unit(
            "is_tanf_enrolled", period
        )
        earned = spm_unit.sum(step_earned)
        from_stepparent = (
            earned - share_of(earned, disregard) + spm_unit.sum(step_unearned)
        )
        return (
            spm_unit("ia_fip_nonexempt_earned_income", period)
            + unearned
            + from_stepparent
        )
