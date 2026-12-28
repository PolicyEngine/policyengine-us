from policyengine_us.model_api import *

# Amounts are stored in single precision, so an exact tie can land a few
# storage steps to either side of the limit. The allowance stays under a cent.
MAX_STORAGE_STEPS = 4
MAX_STORAGE_ERROR = 0.005


def _storage_error(limit):
    steps = MAX_STORAGE_STEPS * np.spacing(np.asarray(limit, dtype=np.float32))
    return min_(steps.astype(np.float64), MAX_STORAGE_ERROR)


class va_tanf_income_eligibility(Variable):
    value_type = bool
    entity = SPMUnit
    label = "VA TANF income eligibility"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=31",
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section50/",
    )

    def formula(spm_unit, period, parameters):
        # Two-step income test per Virginia TANF Manual Section 305.1.
        # Both steps compare the amounts themselves, without rounding.
        # Step 1: gross income may equal the need standard.
        gross_income = spm_unit("va_tanf_gross_income", period)
        need_standard = spm_unit("va_tanf_need_standard", period)
        excess = gross_income.astype(np.float64) - need_standard
        step1_pass = excess <= _storage_error(need_standard)

        # Step 2: countable income must be below the grant standard.
        countable_income = spm_unit("va_tanf_countable_income", period)
        # Expected DCSE collections reserve part of the disregard for payment
        # only. Apply the full eligibility disregard at the second screen.
        expected_by_dcse = spm_unit("va_tanf_child_support_expected_by_dcse", period)
        unearned = spm_unit("va_tanf_unearned_income_before_deductions", period)
        disregard = spm_unit("va_tanf_child_support_disregard", period)
        payment_unearned = spm_unit("va_tanf_countable_unearned_income", period)
        countable_income = countable_income + where(
            expected_by_dcse > 0, max_(unearned - disregard, 0) - payment_unearned, 0
        )
        # Two-parent (TANF-UP) units are screened at the TANF standard unless
        # the separate TANF-UP standards are in effect.
        p_up = parameters(period).gov.states.va.dss.tanf.payment.up_grant_standard
        up_eligible = spm_unit("va_up_tanf_eligibility", period)
        uses_up_standards = up_eligible & p_up.in_effect
        grant_standard = spm_unit("va_tanf_grant_standard", period)
        up_grant_standard = spm_unit("va_tanf_up_grant_standard", period)
        applicable_grant = where(uses_up_standards, up_grant_standard, grant_standard)
        deficit = applicable_grant.astype(np.float64) - countable_income
        step2_pass = deficit > _storage_error(applicable_grant)

        return step1_pass & step2_pass
