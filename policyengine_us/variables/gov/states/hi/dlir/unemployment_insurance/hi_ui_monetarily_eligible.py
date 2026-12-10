from policyengine_us.model_api import *


class hi_ui_monetarily_eligible(Variable):
    """Hawaii UI monetary eligibility under HRS § 383-29(a)(5): base-period
    wages of at least 26 times the weekly benefit amount determined under
    HRS § 383-22(b), and wages in at least two base-period quarters.

    HAR § 12-5-1 applies this test to one twenty-first of high-quarter wages
    before rounding to a whole dollar. The rule changes only the rounding, so
    the § 383-22(b) $5 minimum and annual maximum still apply to the amount
    multiplied by 26.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Hawaii Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0022.htm",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dlir.unemployment_insurance
        high_quarter_wages = person("hi_ui_high_quarter_wages", period)
        base_period_wages = person("hi_ui_base_period_wages", period)
        quarters_with_wages = person("hi_ui_quarters_with_wages", period)
        unrounded_amount = high_quarter_wages / p.wba.divisor
        test_amount = min_(
            max_(unrounded_amount, p.wba.min_amount),
            p.wba.max_amount,
        )
        meets_wages_test = base_period_wages >= (
            p.eligibility.wba_multiple * test_amount
        )
        meets_quarters_test = (
            quarters_with_wages >= p.eligibility.min_quarters_with_wages
        )
        return meets_wages_test & meets_quarters_test
