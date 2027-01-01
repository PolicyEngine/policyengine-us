from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time._care_schedule import (
    billed_time_category,
    care_schedule,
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
        # Weekly billing covers each week of the month. Days or weekly hours
        # entered for the child imply care every week.
        days = (schedule.days_per_week > 0) | (schedule.days_per_month > 0)
        hours_alone = where(days | schedule.mixed_years, 0, schedule.hours_per_week)
        weeks_per_month = (days | (hours_alone > 0)) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        # With only the hours a week, count the fewest days that they fit in.
        fewest_days = np.ceil(hours_alone / 24) * weeks_per_month
        days_per_month = where(
            schedule.days_per_month > 0, schedule.days_per_month, fewest_days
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
