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
        minimum = parameters(
            period
        ).gov.states.sc.dss.ccap.eligibility.minimum_care_hours
        year = period.this_year
        # Weekly hours can be supplied directly or derived from daily hours and weekly days.
        hours = person("childcare_hours_per_week", year)
        has_attendance = (person("childcare_days_per_week", year) > 0) | (
            person("childcare_attending_days_per_month", year) > 0
        )
        # Attendance without known hours retains the full-time assumption.
        return (minimum == 0) | (hours >= minimum) | ((hours == 0) & has_attendance)
