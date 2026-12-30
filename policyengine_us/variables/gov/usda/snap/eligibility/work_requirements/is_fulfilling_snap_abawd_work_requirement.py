from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
)


def passes_in_month_of_wages(person, period, program_hours, threshold):
    """Whether the hours of this month's wages reach the threshold.

    Only for people whose wages SNAP counts in the months received
    (snap_counts_pay_by_month). The year's hours, usual hours x weeks worked,
    follow those wages, up to the usual hours of a full month.
    """
    year = period.this_year
    name = "monthly_employment_income"
    placed = entered_pay(person, year, name)
    if not np.any(placed):
        return placed
    placed = placed & person.spm_unit("snap_counts_pay_by_month", year)
    # The entries can't tell the hours of a business from those on wages.
    for business in (
        "self_employment_income_before_lsr",
        "sstb_self_employment_income_before_lsr",
    ):
        placed = placed & (person(business, year) == 0)
    wages = np.asarray(
        [person(name, month) for month in year.get_subperiods(MONTH)],
        dtype=np.float64,
    )
    year_wages = wages.sum(axis=0)
    placed = placed & (year_wages > 0)
    share = wages[period.start.month - 1] / np.where(placed, year_wages, 1)
    average = person("snap_work_requirement_weekly_hours", year)
    usual = person("weekly_hours_worked_before_lsr", year)
    hours = min_(
        average.astype(np.float64) * WEEKS_IN_YEAR * share,
        usual.astype(np.float64) * WEEKS_IN_YEAR / MONTHS_IN_YEAR,
    )
    hours = hours + program_hours * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    # 20 hours x 24 weeks over six equal months is exactly 80 hours.
    return placed & (np.round(hours, 2) >= threshold)


class is_fulfilling_snap_abawd_work_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Person fulfills the SNAP ABAWD work requirement through hours or workfare"
    definition_period = MONTH
    documentation = (
        "The work test uses usual weekly hours averaged over the year. "
        "When SNAP counts entered wages by month, a worker without business "
        "income can also qualify on the year's hours allocated in proportion "
        "to monthly wages, capped at the usual hours of a full month. "
        "Working 40 hours a week for half a year still passes in all twelve "
        "months. Households without monthly wages keep the annual average."
    )
    reference = "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-24.pdf"

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.work_requirements.abawd
        # Work activity — 7 U.S.C. 2015(o)(2); 7 CFR 273.24(a)(1):
        # (i) work 20 hours per week averaged monthly, which 273.24(a)(1)(i)
        # defines as 80 hours a month, (ii) participate in and comply with a
        # qualifying work program 20+ hours per week, or (iii) any
        # combination. Check the annual average at 52 / 12 weeks per month
        # and, where SNAP counts wages by month, the hours of those wages.
        weekly_hours_worked = person(
            "snap_work_requirement_weekly_hours", period.this_year
        )
        work_program_hours = person("weekly_snap_work_program_hours", period.this_year)
        combined_weekly_hours = weekly_hours_worked + work_program_hours
        monthly_hours = combined_weekly_hours * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        meets_hours_threshold = monthly_hours >= p.monthly_hours_threshold
        meets_hours_threshold = meets_hours_threshold | passes_in_month_of_wages(
            person, period, work_program_hours, p.monthly_hours_threshold
        )
        # (iv) participate in and comply with a workfare program under
        # 7 CFR 273.7(m), which satisfies the requirement regardless of hours.
        is_workfare_participant = person(
            "is_snap_workfare_participant", period.this_year
        )
        is_working = meets_hours_threshold | is_workfare_participant
        return is_working
