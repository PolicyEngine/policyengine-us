from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents
from policyengine_us.variables.gov.states.ut.dws.unemployment_insurance._first_claims import (
    FIRST_CLAIM_DAY,
)


class ut_ui_weekly_benefit_amount(Variable):
    """Weekly benefit under Utah Code § 35A-4-401(2)(a)(ii)-(b)(ii).

    "1/26th minus $5, disregarding any fraction of $1," of high-quarter wages,
    capped at the maximum published for the year in which the claim took effect
    (unemployment_insurance_benefit_year_start_day). No statute, rule or DWS page
    sets a minimum; in 2026 an eligible claimant's lowest amount is $47, from
    high-quarter wages of $1,375 (the $5,500 requirement spread over four quarters). The
    formula follows the statute where 28 rows of the January 2026 benefit
    schedule print $1 more, for high-quarter wages of $20,332.00 through
    $21,059.99 (candidate us-ut:ui-2026-benefit-schedule-misprint).
    """

    value_type = float
    entity = Person
    label = "Utah UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
        "https://web.archive.org/web/20260701215305/https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
    )

    def formula(person, period, parameters):
        wages_cents = whole_cents(
            max_(claim_wages(person)("ut_ui_high_quarter_wages", period), 0)
        ).astype(int)

        def weekly_amount(tree):
            p = tree.gov.states.ut.dws.unemployment_insurance.wba
            # Divide integer cents by 26, disregard the dollar fraction once, then
            # subtract $5.
            statutory_amount = max_(wages_cents // (p.divisor * 100) - p.subtraction, 0)
            return min_(statutory_amount, p.max_amount)

        return read_at_claim_start(
            person, period, parameters, FIRST_CLAIM_DAY, weekly_amount
        )
