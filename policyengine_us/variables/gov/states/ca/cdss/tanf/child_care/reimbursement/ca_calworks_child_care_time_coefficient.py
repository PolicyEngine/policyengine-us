from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time._care_schedule import (
    billed_time_category,
    care_schedule,
    entered_time_category,
    reports_no_care,
)


class ca_calworks_child_care_time_coefficient(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs Child Care time coefficient"
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/child-care/regional-market-rate-ceilings.html"

    def formula(person, period, parameters):
        time_category = billed_time_category(person, period, parameters)
        schedule = care_schedule(person, period, parameters)
        # Regular weekly billing covers each week of the month.
        days = (schedule.days_per_week > 0) | (schedule.days_per_month > 0)
        hours_alone = where(days | schedule.mixed_years, 0, schedule.hours_per_week)
        weeks_per_month = (days | (hours_alone > 0)) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        # With only the hours a week, count the fewest days that they fit in.
        fewest_days = np.ceil(hours_alone / 24) * weeks_per_month
        days_per_month = where(
            schedule.days_per_month > 0, schedule.days_per_month, fewest_days
        )
        # Between the hourly and daily cutoffs (March 2024 through June
        # 2025), even a few visits are billed by the week. Each billed week
        # needs a visit. With only monthly days the schedule assumes one
        # day per week for these short schedules.
        p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
        few_visits = (
            (time_category == "WEEKLY")
            & np.isin(entered_time_category(person, period), ["DAILY", "HOURLY"])
            & (schedule.hours_per_day >= p.hourly_care.daily_child_care_hours_limit)
            & (schedule.hours_per_day < p.daily_care.daily_child_care_hours_limit)
            & (days_per_month > 0)
            & (days_per_month <= 3)
            & ~schedule.mixed_years
        )
        weeks_per_month = where(
            few_visits,
            np.ceil(days_per_month / max_(schedule.days_per_week, 1)),
            weeks_per_month,
        )

        coefficient = select(
            [
                time_category == "HOURLY",
                time_category == "DAILY",
                time_category == "WEEKLY",
            ],
            [schedule.hours_per_month, days_per_month, weeks_per_month],
            default=1,  # Monthly.
        )
        return where(reports_no_care(person, period), 0, coefficient)
