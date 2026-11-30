from policyengine_us.model_api import *


class ky_ktap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kentucky K-TAP due to income"
    definition_period = MONTH
    # PDF pages 6, 8, 12-13
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=6"
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.ktap.eligibility
        gross_income = add(
            spm_unit,
            period,
            ["tanf_gross_earned_income", "tanf_gross_unearned_income"],
        )
        standard_of_need = spm_unit("ky_ktap_standard_of_need", period)
        gross_income_limit = standard_of_need * p.gross_income_limit_rate
        return gross_income <= gross_income_limit

    def formula_2023_02_16(spm_unit, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.ktap
        gross_income = add(
            spm_unit,
            period,
            ["tanf_gross_earned_income", "tanf_gross_unearned_income"],
        )
        child_support = add(spm_unit, period, ["child_support_received"])
        child_support_exclusion = min_(
            child_support, p.income.deductions.child_support_disregard
        )
        unit_size = spm_unit("spm_unit_size", period)
        capped_size = min_(unit_size, p.benefit.max_unit_size)
        gross_income_limit = p.eligibility.gross_income_limit[capped_size]
        return gross_income - child_support_exclusion <= gross_income_limit
