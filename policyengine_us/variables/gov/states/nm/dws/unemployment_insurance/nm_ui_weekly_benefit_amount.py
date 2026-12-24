from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.dws.unemployment_insurance._calculated_weekly_amount import (
    nm_ui_calculated_weekly_amount,
)


class nm_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "New Mexico UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nm_ui_monetarily_eligible"
    reference = (
        # PDF pages 8, 10
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=8",
        "https://www.dws.nm.gov/Portals/0/DM/UI/Unemployment_Insurance_Handbook.pdf#page=6",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.dws.unemployment_insurance.wba
        high_quarter_wages = person("nm_ui_high_quarter_wages", period)
        calculated = nm_ui_calculated_weekly_amount(high_quarter_wages, p)
        # The minimum WBA bars eligibility (nm_ui_monetarily_eligible), so
        # only the maximum applies here. NMSA § 51-1-4(F) rounds benefits down
        # to the next whole dollar.
        return np.floor(min_(calculated, p.max_amount))
