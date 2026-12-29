from policyengine_us.model_api import *

# Every month has at least four of each weekday.
WEEKS_IN_SHORTEST_MONTH = 4


class sc_ccap_weekly_care_hours(Variable):
    value_type = float
    entity = Person
    label = "Weekly child care hours for the South Carolina CCAP"
    definition_period = MONTH
    quantity_type = STOCK
    unit = "hour"
    defined_for = StateCode.SC
    reference = (
        # Full-time, half-time and shorter care count the hours of one week.
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=205",
        # A child has weekly scheduled days, and an absence doesn't change them.
        "https://www.scchildcare.org/media/4vlnla2q/updated-voucher-policy-manual-2022.pdf#page=177",
    )
    documentation = (
        "The child's hours of care in a week, from the weekly hours or else the "
        "hours a day. Zero means that the hours are unknown."
    )

    def formula(person, period, parameters):
        year = period.this_year
        weekly_hours = person("childcare_hours_per_week", year)
        daily_hours = person("childcare_hours_per_day", year)
        weekly_days = person("childcare_days_per_week", year)
        monthly_days = person("childcare_attending_days_per_month", year)
        average_hours = daily_hours * monthly_days * MONTHS_IN_YEAR / WEEKS_IN_YEAR
        # The state counts scheduled days a week. Care on N days a week takes at
        # least 4N days of each month, so 20 days a month are 5 days a week.
        scheduled_days = np.floor(monthly_days / WEEKS_IN_SHORTEST_MONTH)
        return select(
            [weekly_hours > 0, weekly_days > 0],
            [weekly_hours, daily_hours * weekly_days],
            default=max_(average_hours, daily_hours * scheduled_days),
        )
