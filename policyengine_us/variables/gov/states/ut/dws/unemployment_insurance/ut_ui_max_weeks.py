from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ut_ui_max_weeks(Variable):
    """Potential duration under Utah Code § 35A-4-401(4)(b).

    Base-period wages are "multiplied by 27%, disregarding any fraction of $1,
    and divided by the individual's weekly benefit amount, disregarding any
    fraction, but not less than 10 nor more than 26." The model computes both
    steps in integer cents and whole dollars. The 10-week floor cannot bind
    for a monetarily eligible claimant: base-period wages of at least 1.5
    times high-quarter wages always give at least 10 weeks before the bounds.
    """

    value_type = int
    entity = Person
    label = "Utah UI potential duration"
    unit = "week"
    definition_period = YEAR
    defined_for = "ut_ui_monetarily_eligible"
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance.mba
        bpw_cents = whole_cents(
            max_(claim_wages(person)("ut_ui_base_period_wages", period), 0)
        ).astype(int)
        rate_basis_points = np.round(p.base_period_wage_rate * 10_000).astype(int)
        # Cents times basis points over 1,000,000 gives whole dollars, so the
        # floor division drops the fraction of $1 once.
        wage_share_dollars = (bpw_cents * rate_basis_points) // 1_000_000
        wba = person("ut_ui_weekly_benefit_amount", period).astype(int)
        # A zero weekly benefit amount (an ineligible row, or inconsistent wage
        # inputs) divides by 1 instead of 0; its maximum benefit is still zero.
        duration = wage_share_dollars // max_(wba, 1)
        return min_(max_(duration, p.min_weeks), p.max_weeks)
