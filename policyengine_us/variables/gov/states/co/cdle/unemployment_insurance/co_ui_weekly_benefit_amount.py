from policyengine_us.model_api import *


class co_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Colorado UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        # PDF pages 1319-1320.
        "https://olls.info/crs/crs2026-title-08.pdf#page=1319",
        "https://uibestimator.coworkforce.com/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.cdle.unemployment_insurance.wba
        july = parameters(
            period.start.offset(6, MONTH)
        ).gov.states.co.cdle.unemployment_insurance.wba
        claim_month = person("co_ui_claim_start_month", period)
        standard_max = where(
            claim_month >= 7, july.standard_max_amount, p.standard_max_amount
        )
        alternative_max = where(
            claim_month >= 7, july.alternative_max_amount, p.alternative_max_amount
        )
        consecutive_wages = person(
            "co_ui_highest_consecutive_two_quarter_wages", period
        )
        base_period_wages = person("co_ui_base_period_wages", period)
        # § 8-73-102(1)(a): 60% of average weekly wages in the highest
        # consecutive pair of base-period quarters, rounded down.
        standard = clip(
            np.floor(consecutive_wages / p.standard_divisor * p.standard_rate),
            p.min_amount,
            standard_max,
        )
        # § 8-73-102(2): only claimants reaching the first formula's cap
        # qualify for the alternative, and only when it increases the WBA.
        alternative = min_(
            np.floor(base_period_wages / p.alternative_divisor * p.alternative_rate),
            alternative_max,
        )
        return where(standard == standard_max, max_(standard, alternative), standard)
