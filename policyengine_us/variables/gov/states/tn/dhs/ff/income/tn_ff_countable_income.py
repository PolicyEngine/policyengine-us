from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tn.dhs.ff.income._income import (
    group_unearned_income,
)


class tn_ff_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Tennessee Families First countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TN
    reference = "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20081124.pdf#page=19"

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["tn_ff_countable_earned_income", "tanf_gross_unearned_income"],
        )

    def formula_2010_07_01(spm_unit, period, parameters):
        earned = spm_unit("tn_ff_countable_earned_income", period)
        return earned + group_unearned_income(spm_unit, period, parameters)
