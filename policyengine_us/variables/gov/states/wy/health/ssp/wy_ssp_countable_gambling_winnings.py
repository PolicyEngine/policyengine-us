from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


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
        def cents(amount):
            return np.rint(amount.astype(np.float64) * 100)

        year = period.this_year
        annual = person("gambling_winnings", year)
        noncash = max_(cents(person("wy_ssp_noncash_gambling_winnings", year)), 0)
        # Count only this person's entries. A whole-year entry supplies
        # one twelfth each month. An explicit zero rules out a share.
        name = "wy_ssp_monthly_gambling_winnings"
        accounted = noncash.copy()
        for month in year.get_subperiods(MONTH):
            entered = reported(person, name, month)
            receipt = where(entered, max_(cents(person(name, month)), 0), 0)
            accounted += receipt
            if month == period:
                dated = receipt
                zero_reported = entered & (receipt == 0)

        # Match the annual total's storage precision before spreading
        # one twelfth of any remaining cash, even a single cent.
        covered = (accounted / 100).astype(np.float32) >= annual
        recurring = where(
            covered | zero_reported, 0, max_(cents(annual) - accounted, 0) / 12
        )
        deductions = max_(
            cents(person("wy_ssp_gambling_winnings_deductions", period)), 0
        )
        # M200 limits deductions to the payment they relate to.
        return (
            where(
                dated > 0,
                max_(dated - deductions, 0) + recurring,
                max_(recurring - deductions, 0),
            )
            / 100
        )
