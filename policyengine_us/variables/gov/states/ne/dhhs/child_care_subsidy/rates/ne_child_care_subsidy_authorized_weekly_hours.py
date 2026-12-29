from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)


class ne_child_care_subsidy_authorized_weekly_hours(Variable):
    value_type = float
    entity = Person
    unit = "hour"
    definition_period = MONTH
    quantity_type = STOCK
    label = "Nebraska Child Care Subsidy authorized weekly care hours"
    defined_for = StateCode.NE
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=16",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy.activity
        weekly_hours = person("childcare_hours_per_week", period.this_year)
        daily_hours = min_(
            person("childcare_hours_per_day", period.this_year),
            p.max_daily_hours,
        )
        days_per_week = person("childcare_days_per_week", period.this_year)
        # A household can enter weekly hours without a daily schedule.
        scheduled_hours = daily_hours * days_per_week
        # A weekly entry for anyone can suppress the formula for everyone.
        # With no row evidence, keep the weekly array, including its zeros.
        entries = entered_values(person, "childcare_hours_per_week", period.this_year)
        if entries is not None:
            missing = np.array([value is None for value in entries])
            weekly_hours = where(
                missing & (scheduled_hours > 0), scheduled_hours, weekly_hours
            )
        hours = where(
            scheduled_hours > 0, min_(weekly_hours, scheduled_hours), weekly_hours
        )
        return min_(hours, p.max_weekly_hours)
