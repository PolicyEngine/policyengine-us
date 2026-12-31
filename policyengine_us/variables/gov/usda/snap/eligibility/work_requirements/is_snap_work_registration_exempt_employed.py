from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    counted_pay,
)

# 7 CFR 273.10(c)(2)(i) multiplies weekly pay by 4.3 for a month's pay.
WEEKS_PER_MONTH = 4.3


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
        "the year's average earnings, unless the person has business income "
        "or usual hours of 30 or more. "
        "Known limitations: averaging misclassifies people near the 30-hour "
        "threshold, and a part-year worker whose annual earnings reach the "
        "minimum wage x 30 hours x 52 weeks is exempt in every month."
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
        # 7 U.S.C. 2015(d)(2)(E) uses the same thirty hours in both prongs.
        earnings_threshold = (
            parameters(period).gov.dol.minimum_wage * p.weekly_hours_threshold
        )
        # High pay in other months doesn't make a low-pay month exempt. Three
        # cases keep the average: a month without wages can be an absence from
        # a job that goes on, a full-time job can start or end within a month,
        # and the months of business income aren't known.
        pay = counted_pay(person, period, "monthly_employment_income", 0)
        business_income = add(
            person,
            period.this_year,
            [
                "self_employment_income_before_lsr",
                "sstb_self_employment_income_before_lsr",
            ],
        )
        usual_hours = person("weekly_hours_worked_before_lsr", period.this_year)
        month_threshold = np.round(earnings_threshold * WEEKS_PER_MONTH, 2)
        is_low_pay = (
            (pay > 0)
            & (pay < month_threshold)
            & (business_income <= 0)
            & (usual_hours < p.weekly_hours_threshold)
        )
        return (weekly_hours >= p.weekly_hours_threshold) | (
            (weekly_earnings >= earnings_threshold) & ~is_low_pay
        )
