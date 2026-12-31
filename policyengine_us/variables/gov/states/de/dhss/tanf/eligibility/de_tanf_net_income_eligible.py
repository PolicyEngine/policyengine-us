from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.income.de_tanf_mother_income import (
    due_month_income,
)
from policyengine_us.variables.gov.states.de.dhss.tanf.income.earned.de_tanf_earned_income_disregard_month import (
    received_tanf,
)


class de_tanf_net_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Delaware TANF net income eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/delaware/16-Del-Admin-Code-SS-4000-4008",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=9",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/06/Delaware-TANF-State-Plan-2023-2026.pdf#page=6",
    )
    defined_for = StateCode.DE
    documentation = (
        "A family that received TANF in any of the four prior months takes the "
        "recipient test. An entry for receives_tanf carries forward until the "
        "next one, so enter false for the first month without TANF. An entry of "
        "false for is_tanf_enrolled ends it too, for the family and the month or "
        "year entered."
    )

    def formula(spm_unit, period, parameters):
        # Per State Plan Exhibits 1 & 2:
        # Applicants: $90 + childcare, compare to Payment Standard
        # Recipients: $90 + childcare + $30+1/3, compare to Standard of Need
        # A family that received TANF in any of the four prior months takes the
        # recipient test, using each family's corrected receipt history.
        p = parameters(period).gov.states.de.dhss.tanf.income
        is_recipient = received_tanf(spm_unit, period)
        for months_ago in range(1, int(p.recipient_lookback_months) + 1):
            month = period.offset(-months_ago, MONTH)
            is_recipient = is_recipient | received_tanf(spm_unit, month)

        # Income must be below the limit. Round the gap, because amounts are
        # stored in single precision. Some limits end in half a cent, so keep
        # three decimals.
        # Candidate: us-de:tanf-income-equal-to-limit

        # Applicant net income: $90 + childcare only
        applicant_net_income = spm_unit("de_tanf_net_income", period)
        payment_standard = spm_unit("de_tanf_payment_standard", period)
        applicant_eligible = np.round(payment_standard - applicant_net_income, 3) > 0

        # Recipient countable income: $90 + $30 + 1/3 + childcare
        countable_income = spm_unit("de_tanf_countable_income", period)
        standard_of_need = spm_unit("de_tanf_standard_of_need", period)
        recipient_eligible = np.round(standard_of_need - countable_income, 3) > 0

        ordinary = where(is_recipient, recipient_eligible, applicant_eligible)
        # DSSM 4010 tests both parents against three-person need and
        # the mother alone against the one-person applicant limit.
        couple = spm_unit("de_tanf_due_month_couple", period)
        if not np.any(couple):
            return ordinary
        # DSSM 4008.1.1, step 2: the applicant test takes only $90 off wages. After
        # recent TANF, the test takes off what the grant does (State Plan, Exhibit 2).
        person = spm_unit.members
        wages = person("de_tanf_gross_earned_income", period)
        earnings = where(
            spm_unit.project(is_recipient),
            person("de_tanf_countable_earned_income_person", period),
            max_(wages - p.deductions.work_expense, 0),
        )
        father = person("de_tanf_is_unborn_child_father", period)
        both = due_month_income(spm_unit, period, parameters, earnings, 1)
        mother = due_month_income(spm_unit, period, parameters, earnings, ~father)
        both_pass = np.round(standard_of_need - both, 3) > 0
        mother_passes = np.round(payment_standard - mother, 3) > 0
        return where(couple, both_pass & mother_passes, ordinary)
