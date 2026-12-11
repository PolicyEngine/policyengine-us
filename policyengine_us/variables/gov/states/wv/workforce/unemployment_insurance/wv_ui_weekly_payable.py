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

        # Amounts are whole cents in float64, so a sum of inputs that is
        # exactly a dollar amount stays exact until the final floor.
        def cents(amount):
            return np.round(np.asarray(amount, dtype=np.float64) * 100)

        def input_cents(variable):
            return cents(max_(person(variable, period), 0))

        rate = cents(person("wv_ui_weekly_benefit_amount", period))
        # Wages other than bonuses payable for the week.
        other_wages = input_cents("wv_ui_gross_weekly_earnings")
        part_time_wages = input_cents("wv_ui_accepted_part_time_wages")
        # Bonuses payable for the week (any source) and bonuses paid in the
        # week, split by whether the accepted part-time job pays them.
        bonus_payable = input_cents("wv_ui_weekly_bonus_payable")
        other_bonus_paid = input_cents("wv_ui_weekly_bonus_paid")
        part_time_bonus_paid = input_cents("wv_ui_accepted_part_time_bonus_paid")
        # Candidate: us-wv:ui-part-time-employment-earnings-reduction
        # §21A-6-1d(g), in effect from July 1, 2024: wages from accepted
        # part-time employment that are less than the weekly benefit rate
        # leave the benefit "without reduction for those wages". Wages include
        # bonuses (§21A-1A-28(a)); the model tests the job's pay that
        # §21A-6-11 would deduct for the week, its wages payable plus its
        # bonuses paid. At or above the rate, both are deducted.
        part_time_pay = part_time_wages + part_time_bonus_paid
        part_time_exempt = p.part_time_exception_in_effect & (part_time_pay < rate)
        # §21A-6-11 deducts "wages from any source payable or bonus paid", so
        # the model counts each bonus once, in the week it is paid.
        deductible_earnings = (
            other_wages + other_bonus_paid + where(part_time_exempt, 0, part_time_pay)
        )
        # §21A-6-11: the weekly benefit rate less the part in excess of $60,
        # computed to the next lowest multiple of $1, and not below zero.
        earnings_reduction = max_(deductible_earnings - cents(p.disregard), 0)
        partial_benefit = max_(np.floor((rate - earnings_reduction) / 100), 0)
        # §21A-1A-27(2): a claimant who has not been separated from
        # employment is partially unemployed only in a week with wages
        # payable of at least $61 and less than the weekly benefit amount plus
        # $60; in any other week that claimant receives nothing. The test
        # reads wages payable for the week, bonuses payable for it included,
        # not a bonus paid in it for earlier weeks (Myers v. Outdoor Express).
        # A separated claimant keeps the §21A-6-10 post-table (b) path:
        # earnings and any bonus paid are deducted above $60 under §21A-6-11
        # with no minimum.
        not_separated = person("wv_ui_not_separated_from_employment", period)
        wages_payable = other_wages + part_time_wages + bonus_payable
        partially_unemployed = (
            wages_payable >= cents(p.not_separated_min_earnings)
        ) & (wages_payable < rate + cents(p.not_separated_earnings_limit_above_rate))
        return where(not_separated & ~partially_unemployed, 0, partial_benefit)
