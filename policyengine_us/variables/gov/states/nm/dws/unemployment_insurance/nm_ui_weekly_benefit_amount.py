from policyengine_us.model_api import *


class nm_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "New Mexico UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nm_ui_monetarily_eligible"
    reference = (
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=8",
        "https://www.dws.nm.gov/Portals/0/DM/UI/Unemployment_Insurance_Handbook.pdf#page=6",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.dws.unemployment_insurance.wba
        high_quarter_wages = person("nm_ui_high_quarter_wages", period)
        calculated = high_quarter_wages / p.weeks_per_quarter * p.high_quarter_rate
        # NMSA § 51-1-4(F) rounds benefits down to the next whole dollar.
        return np.floor(clip(calculated, p.min_amount, p.max_amount))
