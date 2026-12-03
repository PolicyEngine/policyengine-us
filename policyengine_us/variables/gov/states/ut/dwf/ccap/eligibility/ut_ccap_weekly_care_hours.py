from policyengine_us.model_api import *


class ut_ccap_weekly_care_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = "hour"
    label = "Utah CCAP weekly care hours used for the month"
    documentation = "A value of -1 indicates that care hours are unknown."

    def formula(person, period, parameters):
        reported_hours = person("ut_ccap_reported_weekly_care_hours", period)
        year = period.this_year
        annual_hours = person("childcare_hours_per_week", year)
        annual_report = person("ut_ccap_annual_hours_reported", year)
        fallback = where(annual_report | (annual_hours != 0), max_(annual_hours, 0), -1)
        return where(reported_hours == -1, fallback, max_(reported_hours, 0))
