from policyengine_us.model_api import *


class hi_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Hawaii UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "hi_ui_monetarily_eligible"
    reference = (
        # HRS § 383-23: weekly benefit less wages over the disregard
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0023.htm",
        # HRS § 383-1: unemployment
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0001.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dlir.unemployment_insurance.partial
        weekly_benefit_amount = person("hi_ui_weekly_benefit_amount", period)
        earnings = max_(person("hi_ui_gross_weekly_earnings", period), 0)
        # HRS § 383-1: a week of less than full-time work is a week of
        # unemployment only if the wages payable are less than the weekly
        # benefit amount; otherwise nothing is payable for the week.
        unemployed = earnings < weekly_benefit_amount
        # HRS § 383-23: the weekly benefit amount less wages in excess of the
        # disregard, computed to the next higher multiple of $1.
        excess_earnings = max_(earnings - p.disregard, 0)
        benefit = np.ceil(weekly_benefit_amount - excess_earnings)
        return where(unemployed, benefit, 0)
