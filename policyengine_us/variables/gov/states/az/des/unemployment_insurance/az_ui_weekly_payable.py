from policyengine_us.model_api import *


class az_ui_weekly_payable(Variable):
    """Weekly payment after the earnings test, disregard and rounding."""

    value_type = float
    entity = Person
    label = "Arizona UI payable weekly benefit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/23/00621.htm",
        "https://www.azleg.gov/ars/23/00779.htm",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.az.des.unemployment_insurance.partial
        weekly_benefit = person("az_ui_weekly_benefit_amount", period)
        earnings = person("az_ui_gross_weekly_earnings", period)
        reduction = max_(earnings - p.disregard, 0)
        # Candidate: us-az:ui-partial-benefit-half-dollar
        rounded_benefit = np.floor(weekly_benefit - reduction + 0.5)
        return where(earnings < weekly_benefit, rounded_benefit, 0)
