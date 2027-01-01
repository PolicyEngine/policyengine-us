from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
)
from policyengine_us.variables.gov.usda.snap.income.snap_gross_self_employment_income_person import (
    partnership_profit,
)

# A full month can contain just four weekly or two biweekly paydays.
FEWEST_WEEKS_PAID = 4
# A fifth weekly payday adds a quarter to a month's pay, a third biweekly one half.
MOST_PAY_WITH_EXTRA_PAYDAY = 3 / 2


def is_low_pay_month(person, month, limit):
    pay = person("monthly_employment_income", month)
    return (pay > 0) & (pay < limit)


class is_snap_work_registration_exempt_employed(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from SNAP work registration by working 30 hours weekly or earning the equivalent"
    definition_period = MONTH
    documentation = (
        "Whether the person is exempt from SNAP work registration as an "
        "employed or self-employed person working at least 30 hours weekly "
        "or earning weekly at least the federal minimum wage under 29 U.S.C. "
        "206(a)(1) times 30 hours (7 U.S.C. 2015(d)(2)(E); 7 CFR "
        "273.7(b)(1)(vii)). The exemption also removes the person from the "
        "ABAWD time limit (7 U.S.C. 2015(o)(3)(D)). Hours and earnings are "
        "annual weekly averages (snap_work_requirement_weekly_hours and "
        "snap_work_requirement_weekly_earnings) applied to every month, so "
        "the variable is defined monthly for a later monthly allocation. "
        "A month with lower wages that SNAP counts by month isn't exempt by "
        "the year's average earnings if two conditions hold: "
        "snap_abawd_countable_months_used is entered for the year, and the "
        "month before or after it has such wages too. In a month without farm "
        "profit, people with business income keep the average, and so do people "
        "with usual hours of at least 80 a month in any month with wages. "
        "Low wages are less than four weeks at the weekly threshold "
        "($870 at $7.25 an hour). "
        "Farm profit adds to these earnings by the month: SNAP's figure for the "
        "month (snap_counted_farm_profit) times 12 / 52, whatever the weeks "
        "worked. In a month with farm profit, wages entered for all twelve months "
        "(monthly_employment_income) and other self-employment profit count the "
        "same way if the month has no wages or is a low-pay month as above, with "
        "or without business income. In any other month with farm profit, the "
        "average counts if it is higher. If the month's wages and the higher of "
        "the months beside it differ by half or less, an extra weekly or biweekly "
        "payday can explain that. Then neither the month nor the average counts "
        "for more than a quarter of the lower amount a week, unless the average "
        "exempts the person without farm profit. "
        "Known limitations: averaging misclassifies people near the 30-hour "
        "threshold, and a part-year worker whose annual earnings reach the "
        "minimum wage x 30 hours x 52 weeks is exempt in every month unless "
        "the rules for low pay or farm profit above apply."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2015/#d-2",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(vii)",
        "https://uscode.house.gov/us/usc/t29/s206/#a-1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.work_requirements.general
        year = period.this_year
        weekly_hours = person("snap_work_requirement_weekly_hours", year)
        non_farm = person("snap_work_requirement_weekly_earnings", year)
        # 7 U.S.C. 2015(d)(2)(E) uses the same thirty hours in both prongs.
        earnings_threshold = (
            parameters(period).gov.dol.minimum_wage * p.weekly_hours_threshold
        )
        farm = person("snap_counted_farm_profit", period).astype(np.float64)
        entered = entered_pay(person, year, "monthly_employment_income")
        # High pay in other months doesn't make a low-pay month exempt. The
        # average stays without a count of used months for this year, because
        # the time limit then assumes that all three are used. It stays in a
        # low month that stands alone, because a job can start or end within
        # it, and in a month without wages, which can be an absence from a job
        # that goes on. The months of business income aren't known.
        count = "snap_abawd_countable_months_used"
        count_entered = has_input_for_period(person.simulation, count, year) and (
            person(count, year) >= 0
        )
        limit = np.round(earnings_threshold * FEWEST_WEEKS_PAID, 2)
        months = year.get_subperiods(MONTH)
        i = period.start.month - 1
        beside = months[max(i - 1, 0) : i] + months[i + 1 : i + 2]
        low_beside = np.any(
            [is_low_pay_month(person, month, limit) for month in beside], axis=0
        )
        business_income = add(
            person,
            year,
            [
                "self_employment_income_before_lsr",
                "sstb_self_employment_income_before_lsr",
            ],
        )
        usual_hours = person("weekly_hours_worked_before_lsr", year)
        # Use usual hours in paid months to approximate the time limit's
        # separate 80-hour monthly test (7 CFR 273.24(a)(1)(i)).
        hours_limit = parameters(
            period
        ).gov.usda.snap.work_requirements.abawd.monthly_hours_threshold
        is_low_pay = (
            entered
            & is_low_pay_month(person, period, limit)
            & low_beside
            & count_entered
            & (usual_hours * WEEKS_IN_YEAR / MONTHS_IN_YEAR < hours_limit)
        )
        fails_without_farm = (
            is_low_pay
            & (farm <= 0)
            & (business_income <= 0)
            & person.spm_unit("snap_counts_pay_by_month", year)
        )
        # Farm profit can be entered by the month, so a farm that starts later in the
        # year exempts nobody before then. Beside it, wages that are entered for every
        # month don't exempt anybody before they rise, so a low-pay month or a month
        # without wages counts at its own amounts. In other months the average still
        # counts: farm profit takes no exemption away that the wages alone give.
        wages = person("monthly_employment_income", period)
        # Other business profit counts after costs, as in the yearly average.
        profit = (
            max_(person("self_employment_income_before_lsr", period), 0)
            + max_(person("sstb_self_employment_income_before_lsr", period), 0)
            + partnership_profit(person, period)
        )
        profit = profit * MONTHS_IN_YEAR / WEEKS_IN_YEAR
        # An extra payday in a month, or a 53rd in the year, doesn't raise weekly
        # pay. The month with the lower wages then holds four weeks' pay. Allow a
        # dollar for wages entered in whole dollars.
        pay_beside = np.max(
            [person("monthly_employment_income", month) for month in beside], axis=0
        )
        lower, higher = min_(wages, pay_beside), max_(wages, pay_beside)
        most_a_week = where(
            higher <= lower * MOST_PAY_WITH_EXTRA_PAYDAY + 1,
            lower / FEWEST_WEEKS_PAID,
            np.inf,
        )
        in_month = min_(wages * MONTHS_IN_YEAR / WEEKS_IN_YEAR, most_a_week) + profit
        average = where(
            non_farm >= earnings_threshold,
            non_farm,
            min_(non_farm, most_a_week + profit),
        )
        average = where(is_low_pay | (wages <= 0), 0, average)
        by_month = (farm > 0) & entered
        non_farm = where(by_month, max_(in_month, average), non_farm)
        weekly_earnings = non_farm + farm * MONTHS_IN_YEAR / WEEKS_IN_YEAR
        # A cent a year is $0.0002 a week. Stored amounts can be a hair off.
        return (weekly_hours >= p.weekly_hours_threshold) | (
            (np.round(weekly_earnings - earnings_threshold, 4) >= 0)
            & ~fails_without_farm
        )
