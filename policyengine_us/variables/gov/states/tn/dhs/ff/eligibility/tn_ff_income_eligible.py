from policyengine_us.model_api import *


class tn_ff_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Tennessee Families First income eligible"
    definition_period = MONTH
    # PDF pages 9 and 26
    reference = "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=9"
    defined_for = StateCode.TN

    def formula(spm_unit, period, parameters):
        gross_income = add(
            spm_unit,
            period,
            ["tanf_gross_earned_income", "tanf_gross_unearned_income"],
        )

        p = parameters(period).gov.states.tn.dhs.ff
        unit_size = spm_unit("spm_unit_size", period.this_year)
        need_size = min_(unit_size, p.payment.max_family_size)
        gross_size = min_(unit_size, p.income.max_group_size)

        cns = p.payment.consolidated_need_standard[need_size]
        gis = p.income.gross_income_standard[gross_size]
        gross_income_test = gross_income <= gis

        countable_income = spm_unit("tn_ff_countable_income", period)
        net_income_test = cns - countable_income >= p.income.minimum_deficit

        return gross_income_test & net_income_test
