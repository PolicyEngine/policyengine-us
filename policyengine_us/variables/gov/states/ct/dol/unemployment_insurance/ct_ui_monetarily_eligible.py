from policyengine_us.model_api import *


class ct_ui_monetarily_eligible(Variable):
    """Connecticut UI monetary eligibility under Conn. Gen. Stat.
    § 31-235(a)(3): base-period wages of at least forty times the total
    unemployment benefit rate, after that rate's minimum and maximum. With the
    2026 minimum rate of $44, no claimant qualifies with less than $1,760;
    with the 2027 minimum of $45, less than $1,800.

    The test applies to Connecticut residents (defined_for StateCode.CT) and
    treats them as Connecticut claimants. Interstate claims are not modeled:
    a nonresident whose service was localized in Connecticut
    (§ 31-222(a)(2)) and who claims against Connecticut gets no Connecticut
    benefit, and a resident whose claim lies against another state is still
    tested here.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Connecticut unemployment insurance"
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-235",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.eligibility
        base_period_wages = person("ct_ui_base_period_wages", period)
        weekly_benefit_amount = person("ct_ui_weekly_benefit_amount", period)
        required_wages = p.base_period_wages_multiple * weekly_benefit_amount
        return base_period_wages >= required_wages
