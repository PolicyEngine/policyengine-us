from policyengine_us.model_api import *


class wy_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Wyoming UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "wy_ui_monetarily_eligible"
    reference = (
        "https://wyoleg.gov/statutes/compress/title27.pdf#page=37",
        "https://wyoleg.gov/statutes/compress/title27.pdf#page=16",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wy.dws.unemployment_insurance.partial
        weekly_benefit_amount = person("wy_ui_weekly_benefit_amount", period)
        weekly_earnings = max_(person("wy_ui_gross_weekly_earnings", period), 0)
        disregard = weekly_benefit_amount * p.disregard_rate
        reduction = max_(np.floor(weekly_earnings) - disregard, 0)
        # W.S. 27-3-102(a)(xv): a week with earnings at or above the WBA is
        # not a week of unemployment, so it pays nothing.
        return where(
            weekly_earnings < weekly_benefit_amount,
            max_(np.floor(weekly_benefit_amount - reduction), 0),
            0,
        )
