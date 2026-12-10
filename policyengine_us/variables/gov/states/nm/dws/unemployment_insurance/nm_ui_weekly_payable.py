from policyengine_us.model_api import *


class nm_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "New Mexico UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nm_ui_monetarily_eligible"
    reference = (
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=8",
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=9",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.dws.unemployment_insurance.partial
        wba = person("nm_ui_weekly_benefit_amount", period)
        earnings = max_(person("nm_ui_gross_weekly_earnings", period), 0)
        reduction = max_(earnings - p.disregard_rate * wba, 0)
        partial_base_benefit = max_(wba - reduction, 0)
        allowance = person("nm_ui_dependent_allowance", period)
        return partial_base_benefit + allowance
