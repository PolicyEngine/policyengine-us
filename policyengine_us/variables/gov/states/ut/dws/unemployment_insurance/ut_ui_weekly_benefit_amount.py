from policyengine_us.model_api import *


class ut_ui_weekly_benefit_amount(Variable):
    """Weekly benefit under Utah Code § 35A-4-401(2)(a)(ii)-(b)(ii)."""

    value_type = float
    entity = Person
    label = "Utah UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
        "https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance.wba
        wages_cents = np.round(
            max_(person("ut_ui_high_quarter_wages", period), 0) * 100
        ).astype(int)
        # Divide integer cents by 26, disregard the dollar fraction once, then subtract $5.
        statutory_amount = max_(wages_cents // (p.divisor * 100) - p.subtraction, 0)
        return min_(statutory_amount, p.max_amount)
