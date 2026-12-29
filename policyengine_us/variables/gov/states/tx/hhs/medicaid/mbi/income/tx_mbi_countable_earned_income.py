from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.hhs.medicaid.mbi.income.tx_mbi_gross_earned_income import (
    current_earnings,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.states.tx.hhs.medicaid.mbi.income._tx_mbi_infrequent_income import (
    tx_mbi_infrequent_exclusion,
)


def _earnings_before_student_exclusion(person, period, parameters):
    # M-6110 through M-6130. The approved plan incorporates the SSI
    # calendar-quarter cap in 20 CFR 416.1112(c)(2) for irregular earnings.
    p = parameters(period).gov.ssa.ssi.income.exclusions
    gross = current_earnings(person, period)
    credits = max_(person("tx_mbi_verified_tax_credits", period), 0)
    irregular = tx_mbi_infrequent_exclusion(
        person,
        period,
        "medicaid_ltss_infrequent_or_irregular_earned_income",
        p.infrequent_or_irregular.earned_quarterly_cap,
    )
    return max_(gross - credits - irregular, 0)


def _student_exclusion(person, period, parameters, earnings):
    # M-6140 applies the student limit before the other SSI exclusions.
    # Earlier months can exhaust the calendar-year maximum.
    p = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student

    def eligible(month):
        regular = person("medicaid_ltss_is_ssi_regularly_attending_student", month)
        explicit = person(
            "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker", month
        )
        attending = regular | (
            ~explicit & person("is_full_time_student", month.this_year)
        )
        return (
            attending
            & (person("age_in_month", month) < p.age_limit)
            & tx_mbi_disability(person, month)
        )

    student = eligible(period)
    if not student.any():
        return 0
    prior = sum(
        where(
            eligible(month),
            min_(
                _earnings_before_student_exclusion(person, month, parameters), p.amount
            ),
            0,
        )
        for month in period.this_year.get_subperiods(MONTH)[: period.start.month - 1]
    )
    return where(student, min_(earnings, min_(p.amount, max_(p.cap - prior, 0))), 0)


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
        earnings = _earnings_before_student_exclusion(person, period, parameters)
        student = _student_exclusion(person, period, parameters, earnings)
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
        countable = _apply_ssi_exclusions_monthly(
            earnings - student,
            0,
            parameters,
            period,
            impairment_work_expense=impairment_expenses,
            blind_work_expense=blind_expenses,
        )
        pass_income = where(
            under_age_limit | prior_blind | prior_disabled,
            max_(person("tx_mbi_pass_earned_income", period), 0),
            0,
        )
        return max_(countable - pass_income, 0)


def tx_mbi_disability(person, period):
    return (
        person("meets_ssi_disability_criteria", period.this_year)
        | person("is_blind", period.this_year)
        | (person("social_security_disability", period) > 0)
    )
