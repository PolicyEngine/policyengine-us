from policyengine_us.model_api import *


class dc_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "District of Columbia UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "dc_ui_monetarily_eligible"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/51-107"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.does.unemployment_insurance
        weekly_benefit = person("dc_ui_weekly_benefit_amount", period)
        return np.floor(weekly_benefit * p.mba.weeks)
