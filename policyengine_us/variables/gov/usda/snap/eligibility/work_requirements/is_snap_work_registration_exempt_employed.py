from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    counted_pay,
    hours_in_paid_months,
)

# 7 CFR 273.10(c)(2)(i) multiplies weekly pay by 4.3 for a month's pay.
WEEKS_PER_MONTH = 4.3

# A full month can contain just four weekly or two biweekly paydays.
FEWEST_WEEKS_PAID = 4


def is_low_pay_month(person, month, limit):
    pay = counted_pay(person, month, "monthly_employment_income", 0)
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
        "snap_work_requirement_weekly_earnings) applied to every month. In a "
        "month with wages that SNAP counts by month, weeks worked are divided "
        "among the paid months in proportion to wages, up to usual weekly "
        "hours. That month's pay can also qualify at 4.3 weeks a month. "
        "A month with lower wages that SNAP counts by month isn't exempt by "
        "the year's average earnings if two conditions hold: "
        "snap_abawd_countable_months_used is entered for the year, and the "
        "month before or after it has such wages too. People with business "
        "income or usual hours of at least 80 a month keep the average. "
        "Low wages are less than four weeks at the weekly threshold "
        "($870 at $7.25 an hour). "
        "Known limitations: averaging misclassifies people near the 30-hour "
        "threshold, and a part-year worker whose annual earnings reach the "
        "minimum wage x 30 hours x 52 weeks is exempt in every month unless "
        "the low-pay rule above applies."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2015/#d-2",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(vii)",
        "https://uscode.house.gov/us/usc/t29/s206/#a-1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.work_requirements.general
        weekly_hours = person("snap_work_requirement_weekly_hours", period.this_year)
        weekly_earnings = person(
            "snap_work_requirement_weekly_earnings", period.this_year
        )
        # A month with wages that SNAP counts by month also qualifies by itself.
        pay = counted_pay(person, period, "monthly_employment_income", 0)
        weekly_hours = hours_in_paid_months(person, period.this_year, pay, weekly_hours)
        # 7 U.S.C. 2015(d)(2)(E) uses the same thirty hours in both prongs.
        earnings_threshold = (
            parameters(period).gov.dol.minimum_wage * p.weekly_hours_threshold
        )
        # High pay in other months doesn't make a low-pay month exempt. The
        # average stays without a count of used months for this year, because
        # the time limit then assumes that all three are used. It stays in a
        # low month that stands alone, because a job can start or end within
        # it, and in a month without wages, which can be an absence from a job
        # that goes on. The months of business income aren't known.
        year = period.this_year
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
            is_low_pay_month(person, period, limit)
            & low_beside
            & count_entered
            & (business_income <= 0)
            & (usual_hours * WEEKS_IN_YEAR / MONTHS_IN_YEAR < hours_limit)
        )
        return (
            (weekly_hours >= p.weekly_hours_threshold)
            | ((weekly_earnings >= earnings_threshold) & ~is_low_pay)
            | (pay >= earnings_threshold * WEEKS_PER_MONTH)
        )
