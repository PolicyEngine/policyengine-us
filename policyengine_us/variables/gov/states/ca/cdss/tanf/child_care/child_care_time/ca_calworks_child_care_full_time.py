from policyengine_us.model_api import *


class ca_calworks_child_care_full_time(Variable):
    value_type = bool
    entity = Person
    label = "Whether a child is classified as receiving full-time care for CalWORKs Child Care"
    documentation = (
        "Daily care counts as full-time and hourly care as part-time. Weekly and "
        "monthly care follow the child's hours of care a week. The days and hours "
        "entered stand for the certified schedule, which the state goes by. A "
        "child with no hours entered counts as part-time."
    )
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/CCBs/2024/CCB_24-04.pdf#page=3"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
        year = period.this_year
        entered_hours = person("childcare_hours_per_week", year)
        hours_per_day = person("childcare_hours_per_day", year)
        # When one child's weekly hours are entered, Core gives the others zero
        # and skips the formula that multiplies days by hours.
        scheduled_hours = hours_per_day * person("childcare_days_per_week", year)
        # Care entered by the month has neither, so average the month's hours.
        monthly_hours = hours_per_day * person(
            "childcare_attending_days_per_month", year
        )
        hours = select(
            [entered_hours > 0, scheduled_hours > 0],
            [entered_hours, scheduled_hours],
            default=monthly_hours / p.monthly_care.average_weeks,
        )
        time_category = person("ca_calworks_child_care_time_category", period)
        # Hourly is never full-time.
        # Daily is always full-time.
        # Weekly and monthly depend on meeting the weekly hours threshold.
        time_categories = time_category.possible_values
        daily = time_category == time_categories.DAILY
        weekly_full_time = (time_category == time_categories.WEEKLY) & (
            hours >= p.weekly_care.weekly_child_care_hours_threshold
        )
        monthly_full_time = (time_category == time_categories.MONTHLY) & (
            hours >= p.monthly_care.weekly_child_care_hours_threshold
        )
        return daily | weekly_full_time | monthly_full_time
