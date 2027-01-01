from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


class de_ui_maximum_benefit_amount(Variable):
    documentation = """
    The most the claim can pay in a benefit year: 26 times the weekly benefit
    amount or, if less, 50% of base-period wages, with any fraction of a dollar
    dropped (19 Del. C. § 3313(o)).

    A claimant who falls short of de_ui_meets_requalifying_test loses any wages
    paid after the earlier base period and before the earlier filing
    (§ 3315(6)b.), so that claim uses de_ui_base_period_wages_after_removal and
    the weekly benefit amount those wages give.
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
        base_period_wages = where(
            person("de_ui_meets_requalifying_test", period),
            claim_wages(person)("de_ui_base_period_wages", period),
            claim_wages(person)("de_ui_base_period_wages_after_removal", period),
        )
        wba_cap = p.wba_multiplier * weekly_benefit_amount
        wage_cap = p.base_period_wages_share * max_(base_period_wages, 0)
        return np.floor(min_(wba_cap, wage_cap))
