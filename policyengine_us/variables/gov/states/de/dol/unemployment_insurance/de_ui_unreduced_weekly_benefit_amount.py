from policyengine_us.model_api import *


class de_ui_unreduced_weekly_benefit_amount(Variable):
    """Weekly benefit amount under 19 Del. C. § 3313(t), before any reduction
    under § 3315(6)a. for base-period wages short of 36 times this amount.
    The monetary eligibility test of § 3315(6)a. compares base-period wages
    with this amount.

    The weekly maximum depends on when the benefit year begins: $330 from
    January 1, 2004 (§ 3313(k)), $400 from June 30, 2019 (82 Del. Laws c. 80
    as enacted; the codified § 3313(s) reads July 1, 2019) and $450 from
    April 2, 2023 (§ 3313(t)). This YEAR variable reads parameters on
    January 1, so it applies a mid-year change to the whole calendar year in
    which it covers most days: $400 from 2019 and $450 from 2023.
    """

    value_type = float
    entity = Person
    label = "Delaware UI unreduced weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DE
    reference = (
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        "https://laborfiles.delaware.gov/main/dui/handbook/UI%20Claimant%20Handbook.pdf#page=17",
    )

    def formula(person, period, parameters):
        # § 3313(t): 1/46 of the wages paid in the 2 highest base-period
        # quarters, rounded down to the next whole dollar, and not less than
        # $20 nor more than the weekly maximum ($450 under § 3313(t)).
        p = parameters(period).gov.states.de.dol.unemployment_insurance.wba
        two_quarter_wages = max_(
            person("de_ui_high_quarter_wages", period)
            + person("de_ui_second_high_quarter_wages", period),
            0,
        )
        computed_amount = np.floor(two_quarter_wages / p.divisor)
        return min_(max_(computed_amount, p.min_amount), p.max_amount)
