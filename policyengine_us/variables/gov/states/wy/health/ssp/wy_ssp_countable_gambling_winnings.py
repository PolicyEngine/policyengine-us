from policyengine_us.model_api import *


class wy_ssp_countable_gambling_winnings(Variable):
    value_type = float
    entity = Person
    label = "Countable gambling winnings for Wyoming State Supplemental Payments"
    definition_period = MONTH
    unit = USD
    reference = "https://ecom.wyo.gov/m200-definition-of-terms"

    def formula(person, period, parameters):
        # Reconcile each receipt in cents before summing. A float32
        # residual would fail the statutory zero-income test.
        def cents(amount):
            return np.rint(amount.astype(np.float64) * 100)

        year = period.this_year
        annual = cents(person("gambling_winnings", year))
        receipts = [
            cents(person("wy_ssp_monthly_gambling_winnings", month))
            for month in year.get_subperiods(MONTH)
        ]
        dated = max_(receipts[period.start.month - 1], 0)
        # Spread only the unallocated balance, retaining fractions of a
        # cent when a positive annual remainder is divided across months.
        recurring = max_(annual - max_(sum(receipts), 0), 0) / 12
        deductions = max_(
            cents(person("wy_ssp_gambling_winnings_deductions", period)), 0
        )
        return max_(recurring + dated - deductions, 0) / 100
