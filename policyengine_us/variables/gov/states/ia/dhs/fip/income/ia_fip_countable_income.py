from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.income._parent_diversion import (
    parent_diversion,
)


class ia_fip_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa FIP countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=19"
    )

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["ia_fip_countable_earned_income", "tanf_gross_unearned_income"],
        )

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip
        _, unearned_diversion = parent_diversion(
            spm_unit, period, p, p.payment_standard
        )
        earned = spm_unit("ia_fip_countable_earned_income", period)
        unearned = add(spm_unit, period, ["ia_fip_nonexempt_unearned_income_person"])
        return earned + unearned - unearned_diversion
