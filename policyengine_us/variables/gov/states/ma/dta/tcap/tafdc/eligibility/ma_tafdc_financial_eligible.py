from policyengine_us.model_api import *


class ma_tafdc_financial_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) due to income"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-260",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-281",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        # 106 CMR 704.260(B)(1)(c) excludes income disregarded under
        # 704.270, 704.275, 704.280 and 704.281. Section 704.281 applies
        # to clients, so use the grant's countable income for them.
        # Section 704.280 applies to applicants.
        enrolled = spm_unit("is_tanf_enrolled", period)
        total_countable_income = where(
            enrolled,
            spm_unit("ma_tafdc_applicable_income_grant_amount", period),
            spm_unit("ma_tafdc_applicable_income_for_financial_eligibility", period),
        )
        # PolicyEngine's payment standard is built from the TAFDC income-limit
        # (Need Standard) tables, so it is the applicable Need Standard for this
        # test. Per 106 CMR 704.260, the filing unit is financially eligible
        # when total countable income "does not exceed" (is equal to or less
        # than) the applicable Need Standard, so the boundary is inclusive.
        payment_standard = spm_unit("ma_tafdc_payment_standard", period)

        return total_countable_income <= payment_standard
