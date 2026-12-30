from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ut.dwf.fep.eligibility.ut_fep_eligible import (
    payment_income_cents,
)


class ut_fep(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah Family Employment Program benefit"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-200-239",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/600_Issuances_and_Payments/610-3_Issuance_Determination_-_Financial.htm",
    )
    defined_for = "ut_fep_eligible"

    def formula(spm_unit, period, parameters):
        # Per R986-200-239(6): Benefit = payment standard - countable income
        payment_standard = spm_unit("ut_fep_payment_standard", period)
        countable_income = spm_unit("ut_fep_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_2013_11_01(spm_unit, period, parameters):
        # DWS 610-3, Full Monthly Assistance. Drop cents only after the cap.
        standard = spm_unit("ut_fep_payment_standard", period)
        income = payment_income_cents(spm_unit, period, parameters)
        benefit = max_(standard * 100 - income, 0)
        return np.floor(min_(benefit, standard * 100) / 100)
