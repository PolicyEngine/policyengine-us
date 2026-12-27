from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ri_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm"
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance.wba
        return weekly_amount(person, period, p)


def weekly_amount(person, period, p):
    high = person("ri_ui_high_quarter_wages", period)
    second = person("ri_ui_second_high_quarter_wages", period)
    # § 28-44-6(a)(4), (7): 3.85% of the average of the two highest
    # quarters, rounded down to a whole dollar, within agency limits.
    # Work in whole cents before taking the percentage.
    two_quarters_cents = whole_cents(high) + whole_cents(second)
    calculated = np.floor(np.round(two_quarters_cents * p.rate, 6) / 200)
    return clip(calculated, p.min_amount, p.max_amount)
