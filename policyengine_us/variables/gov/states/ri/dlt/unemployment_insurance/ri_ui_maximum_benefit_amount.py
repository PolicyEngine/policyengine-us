from policyengine_us.model_api import *


class ri_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-9.htm"
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance.mba
        wages = person("ri_ui_base_period_wages", period)
        wba = person("ri_ui_weekly_benefit_amount", period)
        return np.floor(min_(p.base_period_wages_share * wages, p.maximum_weeks * wba))
