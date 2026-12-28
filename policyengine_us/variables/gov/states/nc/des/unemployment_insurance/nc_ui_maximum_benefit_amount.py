from policyengine_us.model_api import *


class nc_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "North Carolina UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.3.html"
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        weekly_benefit = person("nc_ui_weekly_benefit_amount", period)
        max_weeks = person("nc_ui_max_weeks", period)
        return weekly_benefit * max_weeks
