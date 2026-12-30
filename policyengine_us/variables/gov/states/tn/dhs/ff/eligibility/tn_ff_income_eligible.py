from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tn.dhs.ff.income._income import (
    group_earnings,
    group_unearned_income,
)
from policyengine_us.variables.gov.states.tn.dhs.ff._assistance_unit import (
    assistance_unit_size,
)


class tn_ff_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Tennessee Families First income eligible"
    definition_period = MONTH
    reference = "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=26"
    defined_for = StateCode.TN

    def formula(spm_unit, period, parameters):
        gross_income = add(
            spm_unit, period, ["tanf_gross_earned_income", "tanf_gross_unearned_income"]
        )
        p = parameters(period).gov.states.tn.dhs.ff
        unit_size = assistance_unit_size(spm_unit, period)
        need_size = min_(unit_size, p.payment.max_family_size)
        gross_size = min_(unit_size, p.income.max_group_size)
        need = p.payment.consolidated_need_standard[need_size]
        gis = p.income.gross_income_standard[gross_size]
        countable = spm_unit("tn_ff_countable_income", period)
        return (gross_income <= gis) & (countable < need)

    def formula_2010_07_01(spm_unit, period, parameters):
        gross_income = group_earnings(
            spm_unit, period, parameters
        ) + group_unearned_income(spm_unit, period, parameters)

        p = parameters(period).gov.states.tn.dhs.ff
        unit_size = assistance_unit_size(spm_unit, period)
        need_size = min_(unit_size, p.payment.max_family_size)
        gross_size = min_(unit_size, p.income.max_group_size)

        cns = p.payment.consolidated_need_standard[need_size]
        gis = p.income.gross_income_standard[gross_size]
        gross_income_test = gross_income <= gis

        countable_income = spm_unit("tn_ff_countable_income", period)
        net_income_test = countable_income < cns

        return gross_income_test & net_income_test
