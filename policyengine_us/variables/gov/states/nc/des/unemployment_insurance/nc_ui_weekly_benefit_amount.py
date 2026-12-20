from policyengine_us.model_api import *


class nc_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "North Carolina UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.2.html"
    defined_for = "nc_ui_monetarily_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.des.unemployment_insurance.wba
        last_two_quarters_wages = person("nc_ui_last_two_quarters_wages", period)
        return min_(np.floor(last_two_quarters_wages / p.divisor), p.max_amount)
