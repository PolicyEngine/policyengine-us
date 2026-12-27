from policyengine_us.model_api import *


class nc_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "North Carolina UI weekly benefit after earnings"
    unit = USD
    definition_period = YEAR
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.2.html"
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.des.unemployment_insurance.partial
        weekly_benefit = person("nc_ui_weekly_benefit_amount", period)
        weekly_earnings = person("nc_ui_gross_weekly_earnings", period)
        disregard = weekly_benefit * p.disregard_rate
        excess_earnings = max_(weekly_earnings - disregard, 0)
        # Normalize binary floating-point error at cent precision before
        # rounding the benefit down to whole dollars.
        return max_(np.floor(np.round(weekly_benefit - excess_earnings, 2)), 0)
