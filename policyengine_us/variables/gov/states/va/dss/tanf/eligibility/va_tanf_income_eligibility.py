from policyengine_us.model_api import *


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
        # Two-step income test per Virginia TANF Manual Section 305.1
        # Step 1: Gross income <= Need Standard
        gross_income = spm_unit("va_tanf_gross_income", period)
        need_standard = spm_unit("va_tanf_need_standard", period)
        # Monthly conversions and income sums can move exact equality by
        # two float32 increments. Keep the gross boundary inclusive.
        gross_limit = need_standard + 2 * np.spacing(np.abs(need_standard))
        step1_pass = gross_income <= gross_limit

        # Step 2: Countable income must be below the grant standard.
        countable_income = spm_unit("va_tanf_countable_income", period)
        # Two-parent (TANF-UP) units are screened at the TANF standard unless
        # the separate TANF-UP standards are in effect.
        p_up = parameters(period).gov.states.va.dss.tanf.payment.up_grant_standard
        up_eligible = spm_unit("va_up_tanf_eligibility", period)
        uses_up_standards = up_eligible & p_up.in_effect
        grant_standard = spm_unit("va_tanf_grant_standard", period)
        up_grant_standard = spm_unit("va_tanf_up_grant_standard", period)
        applicable_grant = where(uses_up_standards, up_grant_standard, grant_standard)
        # Treat the same roundoff below the grant as equality.
        net_limit = applicable_grant - 2 * np.spacing(np.abs(applicable_grant))
        step2_pass = countable_income < net_limit

        return step1_pass & step2_pass
