from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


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
        # Work in whole cents before rounding up.
        wba_cents = whole_cents(wba)
        disregard_cents = np.round(p.disregard_rate * wba_cents, 6)
        earnings_cents = whole_cents(earnings)
        reduction_cents = max_(earnings_cents - disregard_cents, 0)
        rounded_benefit = np.ceil(max_(wba_cents - reduction_cents, 0) / 100)
        return where(earnings_cents < wba_cents, rounded_benefit, 0)
