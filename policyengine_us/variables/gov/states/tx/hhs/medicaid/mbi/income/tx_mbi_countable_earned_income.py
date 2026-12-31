from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_infrequent_exclusion import (
    ssi_infrequent_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_earnings,
    ssi_student_exclusion,
)


class tx_mbi_countable_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid Buy-In countable earnings for eligibility"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-3200-disability",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820510",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-111",
        "https://www.hhs.texas.gov/sites/default/files/documents/medicaid-chip-state-plan-attachments.pdf#page=181",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-6100-income-eligibility-budget",
        "https://www.law.cornell.edu/cfr/text/20/416.1112",
        "https://www.law.cornell.edu/uscode/text/42/1382a#b_4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.ssi.income.exclusions

        def regular_earnings(month):
            # M-6130. The approved plan incorporates the SSI calendar-quarter
            # cap in 20 CFR 416.1112(c)(2) for irregular earnings.
            irregular = ssi_infrequent_exclusion(
                person,
                month,
                "medicaid_ltss_infrequent_or_irregular_earned_income",
                p.infrequent_or_irregular.earned_quarterly_cap,
            )
            return max_(person("tx_mbi_gross_earned_income", month) - irregular, 0)

        # M-6140 applies the student limit before the other SSI exclusions.
        # Each applicant has a separate budget, so spouses don't share a limit.
        earnings = regular_earnings(period)
        student = ssi_student_exclusion(
            person,
            period,
            parameters,
            lambda month: ssi_student_earnings(
                person, month, parameters, regular_earnings(month)
            ),
            deemor=True,
        )
        under_age_limit = ~person("is_ssi_aged", period.this_year)
        # 1 TAC § 360.111(a)(2) incorporates 20 CFR 416.1112(c)(6)-(9).
        # Preserve the prior-payment exceptions after age 65 and apply
        # only the post-halving work expense provision to blind workers.
        blind = person("is_blind", period.this_year)
        prior_blind = person(
            "medicaid_ltss_received_blind_payments_before_age_65", period
        )
        prior_disabled = person(
            "medicaid_ltss_received_disability_payments_before_age_65", period
        )
        impairment_expenses = where(
            ~blind & (under_age_limit | prior_disabled),
            max_(person("medicaid_ltss_impairment_related_work_expenses", period), 0),
            0,
        )
        blind_expenses = where(
            blind & (under_age_limit | prior_blind),
            max_(person("medicaid_ltss_blind_work_expenses", period), 0),
            0,
        )
        # M-6150 through M-6180 apply the entire general exclusion to
        # earnings even for a worker with unearned income. Impairment
        # expenses precede the half exclusion and blind expenses follow it.
        # Not modeled: verified tax credits (M-6110 and M-6120) and earnings
        # set aside under an approved self-support plan.
        return _apply_ssi_exclusions_monthly(
            earnings - student,
            0,
            parameters,
            period,
            impairment_work_expense=impairment_expenses,
            blind_work_expense=blind_expenses,
        )
