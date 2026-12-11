from policyengine_us.model_api import *


class la_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Louisiana UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83557",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83605",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.lwc.unemployment_insurance.wba
        bpw = person("la_ui_base_period_wages", period)
        eligible = person("la_ui_monetarily_eligible", period)
        # R.S. 23:1592(A): 1/25 of average wages across four quarters,
        # with a fractional dollar rounded down.
        statutory_amount = np.floor(bpw / p.quarters / p.divisor)
        return eligible * min_(max_(statutory_amount, p.min_amount), p.max_amount)
