from policyengine_us.model_api import *


class me_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Maine UI weekly payable benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "me_ui_monetarily_eligible"
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.maine.gov/unemployment/claimsfaq/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.partial
        wba = person("me_ui_weekly_benefit_amount", period)
        allowance = person("me_ui_dependent_allowance", period)
        earnings = person("me_ui_gross_weekly_earnings", period)
        reduced_wba = max_(wba - max_(earnings - p.disregard, 0), 0)
        return np.floor(reduced_wba + allowance)
