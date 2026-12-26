from policyengine_us.model_api import *


class me_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Maine UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.maine.gov/unemployment/claimsfaq/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.wba
        return weekly_amount(person, period, p)


def weekly_amount(person, period, p):
    two_quarter_average = (
        person("me_ui_high_quarter_wages", period)
        + person("me_ui_second_high_quarter_wages", period)
    ) / 2
    amount = np.floor(two_quarter_average / p.divisor)
    return min_(max_(amount, p.min_amount), p.max_amount)
