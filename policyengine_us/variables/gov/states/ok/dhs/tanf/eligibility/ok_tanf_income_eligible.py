from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_income_from_outside_case import (
    outside_income_beside,
)
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_countable_income import (
    member_unearned_income,
)


class ok_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma TANF income eligible"
    definition_period = MONTH
    documentation = (
        "Applicants must have countable income below their assistance unit's "
        "payment standard. The model applies this test starting with the first "
        "full month after the documented September 2015 rule revision."
    )
    reference = (
        # PDF pages 25-27
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2025-perms/25-10%20circ.pdf#page=25",
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        tanf = parameters(period).gov.states.ok.dhs.tanf
        p = tanf.income

        # Per OAC 340:10-3-27: Gross income limit = 185% of State Standard of Need
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        unit_size = spm_unit("ok_tanf_assistance_unit_size", period)
        need_standard = p.need_standard.calc(unit_size)
        # Schedule IX-B brackets backfill before July 2023, so a dated switch
        # starts the children-only standards.
        if tanf.child_only_schedule_in_effect:
            need_standard = where(
                spm_unit("ok_tanf_has_adult", period),
                need_standard,
                p.child_only_need_standard.calc(unit_size),
            )

        # Exclude student earnings before testing gross income (OAC 340:10-3-40).
        gross_income = spm_unit.sum(
            member
            * (
                person("ok_tanf_gross_earned_income_person", period)
                + member_unearned_income(person, period, member, parameters)
            )
        )

        # OAC 340:10-3-57(e)(5) adds what counts from adults outside the case.
        members_pay = spm_unit("ok_tanf_countable_earned_income", period)
        gross_income = gross_income + outside_income_beside(
            spm_unit, period, parameters, members_pay
        )

        # Compare at cent precision to exclude equality despite float storage.
        gross_income = np.round(gross_income.astype(np.float64), 2)
        gross_income_limit = np.round(need_standard * p.gross_income_limit_rate, 2)
        # Candidate: us-ok:tanf-gross-income-limit
        gross_income_eligible = gross_income < gross_income_limit

        if not p.applicant_net_income_test:
            return gross_income_eligible

        is_enrolled = spm_unit("is_tanf_enrolled", period)
        countable_income = spm_unit("ok_tanf_countable_income", period)
        payment_standard = spm_unit("ok_tanf_payment_standard", period)
        return gross_income_eligible & where(
            is_enrolled, True, countable_income < payment_standard
        )
