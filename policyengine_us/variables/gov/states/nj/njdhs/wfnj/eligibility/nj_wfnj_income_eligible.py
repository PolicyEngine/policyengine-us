from policyengine_us.model_api import *


class nj_wfnj_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Jersey WFNJ income eligible"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        # N.J.A.C. 10:90-3.1, 3.3 and 3.18, PDF pages 83, 86 and 124-125.
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=83",
    )

    def formula(spm_unit, period, parameters):
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        gross_income_eligible = spm_unit("nj_wfnj_gross_income_eligible", period)
        countable_income = spm_unit("nj_wfnj_countable_income", period)
        payment_levels = spm_unit("nj_wfnj_payment_levels", period)
        lump_sum_ineligible = spm_unit(
            "nj_wfnj_workers_compensation_lump_sum_ineligible", period
        )
        countable_income_eligible = (countable_income < payment_levels) & (
            ~lump_sum_ineligible
        )

        # Enrolled: countable income test only
        # Not enrolled: both gross income AND countable income tests
        return where(
            is_enrolled,
            countable_income_eligible,
            gross_income_eligible & countable_income_eligible,
        )
