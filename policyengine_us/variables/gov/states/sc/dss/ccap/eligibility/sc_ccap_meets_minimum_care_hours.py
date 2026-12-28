from policyengine_us.model_api import *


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
        p = parameters(period).gov.states.sc.dss.ccap.eligibility
        year = period.this_year
        weekly_hours = person("childcare_hours_per_week", year)
        daily_hours = person("childcare_hours_per_day", year)
        weekly_days = person("childcare_days_per_week", year)
        monthly_days = person("childcare_attending_days_per_month", year)
        # Without weekly days, estimate them from the month's attendance, to the
        # nearest whole day: 20 to 23 days a month are 5 days a week.
        average_days = np.floor(monthly_days * MONTHS_IN_YEAR / WEEKS_IN_YEAR + 0.5)
        days = clip(where(weekly_days > 0, weekly_days, average_days), 0, 7)
        hours = where(weekly_hours > 0, weekly_hours, daily_hours * days)
        # As in the time category, zero hours mean that the hours are unknown,
        # and an unknown schedule does not fail the minimum.
        return (hours == 0) | (hours >= p.minimum_care_hours)
