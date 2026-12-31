from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time._care_schedule import (
    billed_time_category,
    monthly_care_days,
    reports_no_care,
    weekly_care_hours,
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
        hours_per_day = person("childcare_hours_per_day", period.this_year)
        days_per_month = person("childcare_attending_days_per_month", period.this_year)
        days_per_week = person("childcare_days_per_week", period.this_year)
        hours_per_week = person("childcare_hours_per_week", period.this_year)
        # Weekly billing covers each week of the month. Days or weekly hours
        # entered for the child imply care every week.
        in_care = (days_per_week > 0) | (days_per_month > 0) | (hours_per_week > 0)
        weeks_per_month = in_care * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        # Without days a month or hours a day, hourly care goes by the hours a week.
        hours_per_month = hours_per_day * days_per_month
        weekly_hours = weekly_care_hours(person, period, parameters)
        hours_per_month = where(
            hours_per_month > 0, hours_per_month, weekly_hours * weeks_per_month
        )

        coefficient = select(
            [
                time_category == "HOURLY",
                time_category == "DAILY",
                time_category == "WEEKLY",
            ],
            [hours_per_month, monthly_care_days(person, period), weeks_per_month],
            default=1,  # Monthly.
        )
        return where(reports_no_care(person, period), 0, coefficient)
