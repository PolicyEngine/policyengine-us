from policyengine_us.model_api import *


class wa_ui_weekly_payable(Variable):
    """Weekly regular benefit after the statutory earnings deduction."""

    value_type = float
    entity = Person
    label = "Washington UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "wa_ui_monetarily_eligible"
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.130",
        "https://app.leg.wa.gov/wac/default.aspx?cite=192-270-075",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.esd.unemployment_insurance.partial
        weekly_benefit_amount = person("wa_ui_weekly_benefit_amount", period)
        gross_weekly_earnings = person("wa_ui_gross_weekly_earnings", period)
        countable_earnings = max_(gross_weekly_earnings - p.disregard, 0)
        reduced_benefit = weekly_benefit_amount - p.reduction_rate * countable_earnings
        return np.floor(max_(reduced_benefit, 0))
