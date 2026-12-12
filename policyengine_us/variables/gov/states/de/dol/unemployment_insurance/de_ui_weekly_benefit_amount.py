from policyengine_us.model_api import *


class de_ui_weekly_benefit_amount(Variable):
    """Weekly benefit amount payable to a monetarily eligible claimant: the
    19 Del. C. § 3313(t) amount, reduced under § 3315(6)a. by $1 for each $36
    or major fraction of $36 by which base-period wages fall short of 36 times
    that amount. The reduction is zero when base-period wages meet the
    36-times test.
    """

    value_type = float
    entity = Person
    label = "Delaware UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "de_ui_monetarily_eligible"
    reference = (
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        "https://laborfiles.delaware.gov/main/dui/handbook/UI%20Claimant%20Handbook.pdf#page=17",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance
        unreduced_wba = person("de_ui_unreduced_weekly_benefit_amount", period)
        base_period_wages = person("de_ui_base_period_wages", period)
        shortfall = max_(
            p.eligibility.wba_multiplier * unreduced_wba - base_period_wages, 0
        )
        increment = p.wba.shortfall_reduction.increment
        full_increments = np.floor(shortfall / increment)
        remainder = shortfall - full_increments * increment
        # "Major fraction" of an increment means more than half of it.
        increments = full_increments + (remainder > increment / 2)
        reduction = increments * p.wba.shortfall_reduction.amount
        return max_(unreduced_wba - reduction, 0)
