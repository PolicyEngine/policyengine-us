from policyengine_us.model_api import *


class ok_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma TANF income eligible"
    definition_period = MONTH
    documentation = (
        "Applicants must also have countable income below their assistance unit's "
        "payment standard beginning with the December 2023 State Plan."
    )
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.income

        # Per OAC 340:10-3-27: Gross income limit = 185% of State Standard of Need
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        unit_size = spm_unit("spm_unit_size", period) - spm_unit.sum(~member)
        need_standard = p.need_standard.calc(unit_size)
        gross_income_limit = need_standard * p.gross_income_limit_rate

        # Gross income test uses gross income (before disregards)
        gross_income = spm_unit.sum(
            member
            * (
                person("tanf_gross_earned_income", period)
                + person("tanf_gross_unearned_income", period)
            )
        )

        gross_income_eligible = gross_income <= gross_income_limit

        if not p.applicant_net_income_test:
            return gross_income_eligible

        is_enrolled = spm_unit("is_tanf_enrolled", period)
        countable_income = spm_unit("ok_tanf_countable_income", period)
        payment_standard = spm_unit("ok_tanf_payment_standard", period)
        return gross_income_eligible & where(
            is_enrolled, True, countable_income < payment_standard
        )
