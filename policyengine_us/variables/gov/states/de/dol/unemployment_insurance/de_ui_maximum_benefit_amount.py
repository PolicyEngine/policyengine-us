from policyengine_us.model_api import *


class de_ui_maximum_benefit_amount(Variable):
    """Total benefits payable in a benefit year under 19 Del. C. § 3313(o):
    the lesser of 26 times the weekly benefit amount or 50% of base-period
    wages, rounded down to the next whole dollar.
    """

    value_type = float
    entity = Person
    label = "Delaware UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DE
    reference = (
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        "https://laborfiles.delaware.gov/main/dui/handbook/UI%20Claimant%20Handbook.pdf#page=17",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance.mba
        weekly_benefit_amount = person("de_ui_weekly_benefit_amount", period)
        base_period_wages = max_(person("de_ui_base_period_wages", period), 0)
        wba_cap = p.wba_multiplier * weekly_benefit_amount
        wage_cap = p.base_period_wages_share * base_period_wages
        return np.floor(min_(wba_cap, wage_cap))
