from policyengine_us.model_api import *


class hi_ui_monetarily_eligible(Variable):
    """Hawaii UI monetary eligibility under HRS § 383-29(a)(5): base-period
    wages of at least 26 times the weekly benefit amount as HRS § 383-22(b)
    determines it, and wages in at least two base-period quarters. That
    weekly benefit amount is one twenty-first of high-quarter wages, raised
    to the next whole dollar, at least $5 and at most the annual maximum.

    HAR § 12-5-1 directs this test to use one twenty-first of high-quarter
    wages before rounding to a whole dollar. The code follows the statute
    until PolicyEngine rules on the regulation; the open candidate
    us-hi:ui-qualifying-wages-unrounded-wba in source_conflicts/candidates.yaml
    records both readings.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Hawaii Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0022.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dlir.unemployment_insurance.eligibility
        # HRS § 383-22(b) weekly benefit amount: rounded up to a whole dollar,
        # with the $5 minimum and the annual maximum.
        weekly_benefit_amount = person("hi_ui_weekly_benefit_amount", period)
        base_period_wages = person("hi_ui_base_period_wages", period)
        quarters_with_wages = person("hi_ui_quarters_with_wages", period)
        # Candidate: us-hi:ui-qualifying-wages-unrounded-wba
        meets_wages_test = base_period_wages >= p.wba_multiple * weekly_benefit_amount
        meets_quarters_test = quarters_with_wages >= p.min_quarters_with_wages
        return meets_wages_test & meets_quarters_test
