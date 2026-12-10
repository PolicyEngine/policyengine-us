from policyengine_us.model_api import *


class ut_ui_max_weeks(Variable):
    """Potential duration under Utah Code § 35A-4-401(4)(b)."""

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
        bpw_cents = np.round(
            max_(person("ut_ui_base_period_wages", period), 0) * 100
        ).astype(int)
        wba = person("ut_ui_weekly_benefit_amount", period)
        wage_share_dollars = np.floor(bpw_cents * p.base_period_wage_percent / 10_000)
        duration = np.floor(wage_share_dollars / wba)
        return min_(max_(duration, p.min_weeks), p.max_weeks)
