from policyengine_us.model_api import *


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
        reduced_benefit = np.floor(
            weekly_benefit
            + p.addition_before_reduction
            - p.earnings_reduction_rate * earnings
        )
        return min_(weekly_benefit, max_(reduced_benefit, 0))
