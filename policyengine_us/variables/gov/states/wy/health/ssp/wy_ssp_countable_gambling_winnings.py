from policyengine_us.model_api import *


class wy_ssp_countable_gambling_winnings(Variable):
    value_type = float
    entity = Person
    label = "Countable gambling winnings for Wyoming State Supplemental Payments"
    definition_period = MONTH
    unit = USD
    reference = "https://ecom.wyo.gov/m200-definition-of-terms"

    def formula(person, period, parameters):
        annual_winnings = person("gambling_winnings", period.this_year)
        annual_reported = person("wy_ssp_monthly_gambling_winnings", period.this_year)
        monthly_reported = person("wy_ssp_monthly_gambling_winnings", period)
        # Spread the rest of the annual total evenly over the year.
        recurring_winnings = max_(annual_winnings - max_(annual_reported, 0), 0) / 12
        deductions = person("wy_ssp_gambling_winnings_deductions", period)
        return max_(
            recurring_winnings + max_(monthly_reported, 0) - max_(deductions, 0), 0
        )
