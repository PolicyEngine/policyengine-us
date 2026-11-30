from policyengine_us.model_api import *


class md_tca(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland Temporary Cash Assistance"
    unit = USD
    definition_period = MONTH
    defined_for = "md_tca_eligible"
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.17.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.md.tca
        grant_standard = spm_unit("md_tca_maximum_benefit", period)
        countable_income = spm_unit("md_tca_countable_income", period)

        # A supplied countable-income amount already includes disregards.
        simulation = spm_unit.simulation
        supplied_countable_income = any(
            simulation._get_recorded_input_array(variable, period) is not None
            for variable in (
                "md_tca_countable_income",
                "md_tca_countable_earned_income",
            )
        )
        if not supplied_countable_income:
            # Use the recipient disregard for an approved applicant's payment.
            gross_earned = spm_unit("md_tca_gross_earned_income", period)
            childcare = spm_unit("md_tca_childcare_deduction", period)
            recipient_rate = p.income.deductions.earned.recipient
            payment_earnings = max_(gross_earned * (1 - recipient_rate) - childcare, 0)
            eligibility_earnings = spm_unit("md_tca_countable_earned_income", period)
            is_enrolled = spm_unit("is_tanf_enrolled", period)
            countable_income = countable_income + where(
                is_enrolled, 0, payment_earnings - eligibility_earnings
            )

        # Net countable income is rounded down to the nearest dollar before
        # it is deducted (COMAR 07.03.03.13 E(1)). Rounding to cents first
        # keeps float error from moving the income to the dollar below.
        countable_income = np.floor(np.round(countable_income, 2))
        benefit = max_(grant_standard - countable_income, 0)
        capped_benefit = min_(benefit, grant_standard)
        # A benefit is issued only when the unit is eligible for at least
        # the minimum (COMAR 07.03.03.13 E(2)).
        return where(capped_benefit >= p.minimum_payment, capped_benefit, 0)
