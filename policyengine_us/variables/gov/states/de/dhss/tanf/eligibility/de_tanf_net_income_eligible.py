from policyengine_us.model_api import *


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

    def formula(spm_unit, period, parameters):
        # Per State Plan Exhibits 1 & 2:
        # Applicants: $90 + childcare, compare to Payment Standard
        # Recipients: $90 + childcare + $30+1/3, compare to Standard of Need
        # A family that received TANF in any of the four prior months takes the
        # recipient test. Read reported receipt too: when another family in the
        # run enters is_tanf_enrolled for a month, this one's reads false. Once
        # the family reports that receipt has ended, read only the months that
        # it entered, not the entry carried into the months between.
        p = parameters(period).gov.states.de.dhss.tanf.income
        is_recipient = spm_unit("is_tanf_enrolled", period)
        still_reported = spm_unit("receives_tanf", period)
        for months_ago in range(1, int(p.recipient_lookback_months) + 1):
            month = period.offset(-months_ago, MONTH)
            reported = spm_unit("receives_tanf", month)
            if not has_input_for_period(spm_unit.simulation, "receives_tanf", month):
                reported = reported & still_reported
            is_recipient = is_recipient | spm_unit("is_tanf_enrolled", month) | reported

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

        return where(is_recipient, recipient_eligible, applicant_eligible)
