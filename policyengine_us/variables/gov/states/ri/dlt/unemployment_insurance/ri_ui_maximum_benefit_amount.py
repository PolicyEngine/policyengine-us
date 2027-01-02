from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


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
        wages = claim_wages(person)("ri_ui_base_period_wages", period)
        wba = person("ri_ui_weekly_benefit_amount", period)
        # Work in whole cents before taking a percentage and rounding down.
        wages_cents = whole_cents(wages)
        wage_limit = np.round(wages_cents * p.base_period_wages_share, 6) / 100
        return np.floor(min_(wage_limit, p.maximum_weeks * wba))
