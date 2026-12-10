from policyengine_us.model_api import *


class nm_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for New Mexico Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.NM
    reference = (
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=8",
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=14",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.dws.unemployment_insurance
        quarters = person("nm_ui_quarters_with_wages", period)
        return quarters >= p.eligibility.quarters_with_wages
