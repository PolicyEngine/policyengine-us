from policyengine_us.model_api import *


class ct_tfa_disregard_month(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Connecticut TFA recipient month above the poverty guideline"
    definition_period = MONTH
    reference = "https://cga.ct.gov/current/pub/chap_319s.htm#sec_17b-112"
    defined_for = StateCode.CT

    def formula_2024_01_01(spm_unit, period, parameters):
        enrolled = spm_unit("is_tanf_enrolled", period)
        if not enrolled.any():
            return enrolled
        # Recover annual cents before adding earners, so a split paycheck
        # at the guideline does not start a disregard period.
        annual_cents = 100 * MONTHS_IN_YEAR
        earnings = spm_unit.members("tanf_gross_earned_income", period)
        earnings_cents = spm_unit.sum(
            np.rint(earnings.astype(np.float64) * annual_cents)
        )
        fpg = spm_unit("ct_tfa_fpg", period)
        fpg_cents = np.rint(fpg.astype(np.float64) * annual_cents)
        return enrolled & (earnings_cents > fpg_cents)
