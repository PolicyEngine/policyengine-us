from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf._tanf_history import (
    current_tanf_enrollment,
    reported_tanf_status,
)
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility._pregnancy_budget import (
    mother_countable_income,
    need_for_family_size,
    uses_due_month_couple_budget,
)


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
        is_recipient = current_tanf_enrollment(spm_unit, period)
        p = parameters(period).gov.states.de.dhss.tanf.income
        for months_ago in range(1, p.recipient_lookback_months + 1):
            prior_month = period.offset(-months_ago)
            is_recipient = (
                is_recipient
                | reported_tanf_status(spm_unit, "is_tanf_enrolled", prior_month)
                | reported_tanf_status(spm_unit, "receives_tanf", prior_month)
            )

        applicant_net_income = spm_unit("de_tanf_net_income", period)
        payment_standard = spm_unit("de_tanf_payment_standard", period)
        applicant_eligible = applicant_net_income < payment_standard

        countable_income = spm_unit("de_tanf_countable_income", period)
        standard_of_need = spm_unit("de_tanf_standard_of_need", period)
        recipient_eligible = countable_income < standard_of_need

        eligible = where(is_recipient, recipient_eligible, applicant_eligible)
        due_month_couple = uses_due_month_couple_budget(spm_unit, period)
        if due_month_couple.any():
            couple_net = where(is_recipient, countable_income, applicant_net_income)
            three_person_need = need_for_family_size(spm_unit, period, parameters, 3)
            one_person_need = need_for_family_size(spm_unit, period, parameters, 1)
            mother_net = mother_countable_income(spm_unit, period, parameters)
            couple_eligible = (couple_net < three_person_need) & (
                mother_net < one_person_need
            )
            eligible = where(due_month_couple, couple_eligible, eligible)
        return eligible
