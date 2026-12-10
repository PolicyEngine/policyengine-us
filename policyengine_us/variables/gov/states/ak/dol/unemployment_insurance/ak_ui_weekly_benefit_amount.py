from policyengine_us.model_api import *


class ak_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI weekly benefit amount excluding dependents"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = ("https://www.akleg.gov/basis/statutes.asp#23.20.350",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance
        wages = person("ak_ui_adjusted_base_period_wages", period)
        # The benefit schedule starts at the minimum base-period wages.
        start = p.eligibility.min_base_period_wages
        increments = np.floor((wages - start) / p.wba.wage_increment)
        amount = p.wba.min_amount + increments * p.wba.benefit_increment
        return min_(amount, p.wba.max_amount)
