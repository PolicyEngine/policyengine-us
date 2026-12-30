from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class dc_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "District of Columbia UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "dc_ui_monetarily_eligible"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.does.unemployment_insurance.partial
        weekly_benefit = person("dc_ui_weekly_benefit_amount", period)
        earnings = max_(person("dc_ui_gross_weekly_earnings", period), 0)
        # Work in whole cents before taking a percentage and rounding down.
        earnings_cents = whole_cents(earnings)
        reduction = np.round(earnings_cents * p.earnings_reduction_rate, 6) / 100
        reduced_benefit = np.floor(
            np.round(weekly_benefit + p.addition_before_reduction - reduction, 6)
        )
        return min_(weekly_benefit, max_(reduced_benefit, 0))
