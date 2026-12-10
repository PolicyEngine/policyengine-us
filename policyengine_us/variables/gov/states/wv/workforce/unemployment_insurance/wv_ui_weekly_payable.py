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
        "https://code.wvlegislature.gov/21A-1A-27/",
        # PDF pages 9 (§21A-6-1d(g)) and 27 (§21A-6-10 post-table (b))
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=9",
        # Myers v. Outdoor Express, PDF pages 14-16 (opinion pages 12-14)
        "https://www.courtswv.gov/sites/default/pubfilesmnt/2023-12/14-0315.pdf#page=14",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wv.workforce.unemployment_insurance.partial
        weekly_benefit_amount = person("wv_ui_weekly_benefit_amount", period)
        # Wages payable for the claimed week, and a bonus paid in the week
        # for earlier weeks, are separate inputs, so each is counted once.
        other_wages = max_(person("wv_ui_gross_weekly_earnings", period), 0)
        part_time_wages = max_(person("wv_ui_accepted_part_time_wages", period), 0)
        bonus_paid = max_(person("wv_ui_weekly_bonus_paid", period), 0)
        # Candidate: us-wv:ui-part-time-employment-earnings-reduction
        # §21A-6-1d(g), in effect from July 1, 2024: wages from accepted
        # part-time employment that are less than the weekly benefit rate
        # leave the benefit "without reduction for those wages". Wages from
        # such a job of at least the rate are deducted like other earnings.
        part_time_exempt = p.part_time_exception_in_effect & (
            part_time_wages < weekly_benefit_amount
        )
        deductible_earnings = (
            other_wages + where(part_time_exempt, 0, part_time_wages) + bonus_paid
        )
        # §21A-6-11: the weekly benefit rate less wages from any source
        # payable or bonus paid in excess of $60, computed to the next lowest
        # multiple of $1, and not below zero.
        earnings_reduction = max_(deductible_earnings - p.disregard, 0)
        partial_benefit = max_(np.floor(weekly_benefit_amount - earnings_reduction), 0)
        # §21A-1A-27(2): a claimant who has not been separated from
        # employment is partially unemployed only in a week with wages of at
        # least $61 and less than the weekly benefit amount plus $60; in any
        # other week that claimant receives nothing. The test reads wages
        # payable for the week, not a bonus paid in it for earlier weeks
        # (Myers v. Outdoor Express). A separated claimant keeps the
        # §21A-6-10 post-table (b) path: earnings and any bonus paid are
        # deducted above $60 under §21A-6-11 with no minimum.
        not_separated = person("wv_ui_not_separated_from_employment", period)
        wages_payable = other_wages + part_time_wages
        partially_unemployed = (wages_payable >= p.not_separated_min_earnings) & (
            wages_payable
            < weekly_benefit_amount + p.not_separated_earnings_limit_above_rate
        )
        return where(not_separated & ~partially_unemployed, 0, partial_benefit)
