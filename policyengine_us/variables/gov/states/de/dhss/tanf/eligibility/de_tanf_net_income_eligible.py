from policyengine_us.model_api import *


class de_tanf_net_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Delaware TANF net income eligible"
    definition_period = MONTH
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=13",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=9",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        # Per State Plan Exhibits 1 & 2:
        # Applicants: $90 + childcare, compare to Payment Standard
        # Recipients: $90 + childcare + $30+1/3, compare to Standard of Need
        is_recipient = spm_unit("is_tanf_enrolled", period)
        p = parameters(period).gov.states.de.dhss.tanf.income
        simulation = spm_unit.simulation
        for months_ago in range(1, p.recipient_lookback_months + 1):
            prior_month = period.offset(-months_ago)
            prior_enrollment = spm_unit("is_tanf_enrolled", prior_month)
            # Count enrollment reported for this month of the lookback.
            reported = has_input_for_period(
                simulation, "is_tanf_enrolled", prior_month
            ) or has_input_for_period(simulation, "receives_tanf", prior_month)
            is_recipient = is_recipient | (reported & prior_enrollment)

        # Applicant net income: $90 + childcare only
        applicant_net_income = spm_unit("de_tanf_net_income", period)
        payment_standard = spm_unit("de_tanf_payment_standard", period)
        applicant_eligible = applicant_net_income <= payment_standard

        # Recipient countable income: $90 + $30 + 1/3 + childcare
        countable_income = spm_unit("de_tanf_countable_income", period)
        standard_of_need = spm_unit("de_tanf_standard_of_need", period)
        recipient_eligible = countable_income <= standard_of_need

        return where(is_recipient, recipient_eligible, applicant_eligible)
