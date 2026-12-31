from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ut_ui_weekly_payable(Variable):
    """Weekly payment under Utah Code § 35A-4-401(3).

    The weekly benefit amount less earnings "in excess of 30% of the
    individual's weekly benefit amount"; the resulting payment disregards any
    fraction of $1. A week with earnings equal to or more than the weekly
    benefit amount pays nothing (§ 35A-4-207(1)(a), R994-401-301(1)). The
    model computes in integer cents and drops the fraction of $1 once.
    """

    value_type = float
    entity = Person
    label = "Utah UI weekly payable benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "ut_ui_monetarily_eligible"
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S207_2025050720250507.html",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-301",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance.partial
        wba_cents = whole_cents(person("ut_ui_weekly_benefit_amount", period)).astype(
            int
        )
        earnings_cents = whole_cents(
            max_(person("ut_ui_gross_weekly_earnings", period), 0)
        ).astype(int)
        disregard_cents = np.round(wba_cents * p.disregard_rate).astype(int)
        excess_cents = max_(earnings_cents - disregard_cents, 0)
        payable = max_(wba_cents - excess_cents, 0) // 100
        return where(earnings_cents < wba_cents, payable, 0)
