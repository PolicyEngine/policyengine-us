from policyengine_us.model_api import *


class nd_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "North Dakota UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nd_ui_monetarily_eligible"
    reference = (
        "https://ndlegis.gov/cencode/t52c01.pdf#page=12",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=9",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.jsnd.unemployment_insurance.partial
        wba = person("nd_ui_weekly_benefit_amount", period)
        earnings = max_(person("nd_ui_gross_weekly_earnings", period), 0)
        reduction = max_(earnings - p.disregard_rate * wba, 0)
        rounded_benefit = np.ceil(max_(wba - reduction, 0))
        return where(earnings < wba, rounded_benefit, 0)
