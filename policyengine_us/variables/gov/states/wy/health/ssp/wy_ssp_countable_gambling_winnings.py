from policyengine_us.model_api import *


class wy_ssp_countable_gambling_winnings(Variable):
    value_type = float
    entity = Person
    label = "Countable gambling winnings for Wyoming State Supplemental Payments"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=7",
        "https://ecom.wyo.gov/m200-definition-of-terms",
    )

    def formula(person, period, parameters):
        # W.S. 42-2-103(d) tests each calendar month, and M200 lists lottery
        # winnings as a lump sum. gambling_winnings has no month of receipt,
        # so only cash entered for this month counts.
        # Net the prize in cents: a leftover fraction of a cent from float32
        # would fail the zero-income test.
        def cents(amount):
            return np.rint(amount.astype(np.float64) * 100)

        winnings = cents(person("wy_ssp_monthly_gambling_winnings", period))
        deductions = max_(
            cents(person("wy_ssp_gambling_winnings_deductions", period)), 0
        )
        return max_(winnings - deductions, 0) / 100
