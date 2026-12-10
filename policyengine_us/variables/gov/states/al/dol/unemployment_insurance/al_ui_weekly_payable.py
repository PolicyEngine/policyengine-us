from policyengine_us.model_api import *


class al_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Alabama UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "al_ui_monetarily_eligible"
    reference = (
        "https://alaleg.gov/code-of-alabama?section=25-4-71",
        "https://alaleg.gov/code-of-alabama?section=25-4-73",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance.partial
        wba = person("al_ui_weekly_benefit_amount", period)
        earnings = person("al_ui_gross_weekly_earnings", period)
        benefit = wba - max_(earnings - wba * p.disregard_rate, 0)
        return where(earnings < wba, np.floor(max_(benefit, 0) + 0.5), 0)
