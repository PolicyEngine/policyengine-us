from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sc.dss.ccap._reported_person_input import (
    reported_person_input,
)


class sc_ccap_meets_minimum_care_hours(Variable):
    value_type = bool
    entity = Person
    label = "Meets the minimum child care hours for the South Carolina CCAP standard pathway"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=89",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=94",
    )

    def formula(person, period, parameters):
        minimum = parameters(
            period
        ).gov.states.sc.dss.ccap.eligibility.minimum_care_hours
        year = period.this_year
        reported_weekly = reported_person_input(
            person, "childcare_hours_per_week", year
        )
        reported_daily = reported_person_input(person, "childcare_hours_per_day", year)
        weekly_hours = person("childcare_hours_per_week", year)
        daily_hours = person("childcare_hours_per_day", year)
        weekly_days = person("childcare_days_per_week", year)
        monthly_days = person("childcare_attending_days_per_month", year)
        # Estimate days per week from monthly attendance when weekly days are missing.
        average_days = monthly_days * MONTHS_IN_YEAR / WEEKS_IN_YEAR
        days = clip(where(weekly_days > 0, weekly_days, average_days), 0, 7)
        hours = where(reported_weekly, weekly_hours, daily_hours * days)
        unknown_hours = ~(reported_weekly | reported_daily)
        has_attendance = (weekly_days > 0) | (monthly_days > 0)
        return (minimum == 0) | (hours >= minimum) | (unknown_hours & has_attendance)
