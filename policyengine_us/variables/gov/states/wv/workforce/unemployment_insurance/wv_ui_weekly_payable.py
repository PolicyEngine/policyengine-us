from policyengine_us.model_api import *


class wv_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "West Virginia UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "wv_ui_monetarily_eligible"
    reference = (
        "https://code.wvlegislature.gov/21A-6-11/",
        # PDF pages 9 (§21A-6-1d(g)) and 27 (§21A-6-10 post-table (b))
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=9",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wv.workforce.unemployment_insurance.partial
        weekly_benefit_amount = person("wv_ui_weekly_benefit_amount", period)
        gross_weekly_earnings = max_(person("wv_ui_gross_weekly_earnings", period), 0)
        # §21A-6-11: the weekly benefit rate less wages in excess of $60,
        # computed to the next lowest multiple of $1. Earnings of the weekly
        # rate plus $60 or more end partial unemployment (§21A-1A-27(2)),
        # which the floor at zero reproduces.
        earnings_reduction = max_(gross_weekly_earnings - p.disregard, 0)
        partial_benefit = max_(np.floor(weekly_benefit_amount - earnings_reduction), 0)
        # §21A-6-1d(g): a claimant who accepts part-time employment paying
        # less than the weekly benefit rate keeps benefits without reduction
        # for those wages.
        accepted_part_time = person("wv_ui_accepted_part_time_employment", period)
        unreduced = accepted_part_time & (gross_weekly_earnings < weekly_benefit_amount)
        return where(unreduced, weekly_benefit_amount, partial_benefit)
