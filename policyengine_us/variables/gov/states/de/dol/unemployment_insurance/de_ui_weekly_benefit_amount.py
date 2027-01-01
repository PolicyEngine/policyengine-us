from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


class de_ui_weekly_benefit_amount(Variable):
    documentation = """
    What the claim pays for a full week: the 19 Del. C. § 3313(t) amount, less
    $1 for each $36, or major fraction of $36, by which base-period wages fall
    short of 36 times that amount (§ 3315(6)a.). Wages that meet the 36 times
    bring no reduction. A claimant who is not monetarily eligible gets zero.

    Most claims use de_ui_base_period_wages. A claimant who falls short of
    de_ui_meets_requalifying_test loses any wages paid after the earlier base
    period and before the earlier filing (§ 3315(6)b.), so that claim uses
    de_ui_base_period_wages_after_removal and the amount that the wages left
    give.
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
        base_period_wages = where(
            person("de_ui_meets_requalifying_test", period),
            claim_wages(person)("de_ui_base_period_wages", period),
            claim_wages(person)("de_ui_base_period_wages_after_removal", period),
        )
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
