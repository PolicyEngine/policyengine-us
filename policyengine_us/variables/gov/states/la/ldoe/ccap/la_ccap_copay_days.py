from policyengine_us.model_api import *


class la_ccap_copay_days(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Louisiana CCAP days billed for the copay"
    unit = "day"
    # PDF pages 1, 42-44.
    reference = "https://doe.louisiana.gov/docs/default-source/early-childhood/approved-2025-2027-ccdf-state-plan.pdf#page=42"
    defined_for = "la_ccap_eligible_child"

    def formula(person, period, parameters):
        return person("la_ccap_monthly_days", period)

    def formula_2024_10_01(person, period, parameters):
        p = parameters(period).gov.states.la.ldoe.ccap.payment
        days_per_week = person("childcare_days_per_week", period.this_year)
        hours_per_week = person("childcare_hours_per_week", period.this_year)
        attendance_days = days_per_week * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        # The per-child fee depends on income and family size.
        # Use the scale's full month when hours are the only schedule input.
        return where(
            days_per_week > 0,
            min_(attendance_days, p.max_monthly_days),
            where(hours_per_week > 0, p.max_monthly_days, 0),
        )
