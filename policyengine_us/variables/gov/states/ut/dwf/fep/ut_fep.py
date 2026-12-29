from policyengine_us.model_api import *


class ut_fep(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah Family Employment Program benefit"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/600_Issuances_and_Payments/"
        "610-3_Issuance_Determination_-_Financial.htm",
    )
    defined_for = "ut_fep_eligible"

    def formula(spm_unit, period, parameters):
        # Per R986-200-239(6): Benefit = payment standard - countable income
        payment_standard = spm_unit("ut_fep_payment_standard", period)
        countable_income = spm_unit("ut_fep_countable_income", period)
        # Restore half cents after float32 storage. Even $0.005 of income
        # reduces a whole-dollar payment by one dollar at issuance.
        income = np.rint(countable_income.astype(np.float64) * 200) / 200
        benefit = min_(max_(payment_standard - income, 0), payment_standard)
        return np.floor(benefit)
