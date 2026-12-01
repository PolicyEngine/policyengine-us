from policyengine_us.model_api import *


class ok_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma TANF income eligible"
    definition_period = MONTH
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2025-perms/25-10%20circ.pdf#page=27"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.income

        # Per OAC 340:10-3-27: Gross income limit = 185% of State Standard of Need
        unit_size = spm_unit("spm_unit_size", period)
        need_standard = p.need_standard.calc(unit_size)
        gross_income_limit = need_standard * p.gross_income_limit_rate

        # Gross income test uses gross income (before disregards)
        gross_income = add(
            spm_unit,
            period,
            ["tanf_gross_earned_income", "tanf_gross_unearned_income"],
        )

        return gross_income <= gross_income_limit

    def formula_2023_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.income
        members = spm_unit.members
        unit_size = spm_unit("ok_tanf_assistance_unit_size", period)
        has_adult = spm_unit.any(members("ok_tanf_is_payable_adult", period))
        need_standard = where(
            has_adult,
            p.need_standard.calc(unit_size),
            p.child_only_need_standard.calc(unit_size),
        )
        earned = members("tanf_gross_earned_income", period)
        unearned = members("tanf_gross_unearned_income", period)
        receives_ssi = members("ok_tanf_receives_ssi", period)
        gross_income = spm_unit.sum(where(receives_ssi, 0, earned + unearned))
        gross_limit = need_standard * p.gross_income_limit_rate
        # OAC 340:10-3-27 denies at the ceiling. Compare both amounts in cents.
        return np.round(gross_income.astype(np.float64), 2) < np.round(gross_limit, 2)
