from policyengine_us.model_api import *


class childcare_hours_per_week(Variable):
    value_type = float
    entity = Person
    label = "Child care hours per week"
    definition_period = YEAR
    unit = "hour"
    # Negative zero preserves the numeric default while letting callers
    # distinguish an omitted weekly input from a reported zero.
    default_value = -0.0

    def formula(person, period, parameters):
        days_per_week = person("childcare_days_per_week", period)
        hours_per_day = person("childcare_hours_per_day", period)
        weekly_hours = days_per_week * hours_per_day
        return where(weekly_hours == 0, -0.0, weekly_hours)
