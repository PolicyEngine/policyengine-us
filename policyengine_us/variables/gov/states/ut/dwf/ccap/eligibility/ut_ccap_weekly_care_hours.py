from policyengine_us.model_api import *


class ut_ccap_weekly_care_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = "hour"
    defined_for = StateCode.UT
    label = "Utah CCAP weekly child care hours"
    documentation = (
        "The child's entered weekly hours of care, or else days a week times hours "
        "a day. Once hours are entered for one covered child, a brother or sister "
        "without hours counts as not in care, unless a positive charge is entered "
        "for that child. So enter the hours of every child in care. With a family "
        "bill, a covered child's hours in free care (entered charge of 0) don't "
        "have this effect, but an uncovered sibling's hours in paid care do."
    )
    reference = "https://jobs.utah.gov/Infosource/eligibilitymanual/600_Issuances_and_Payments/620-1_Needs_Test_-_ESCC.htm"

    def formula(person, period, parameters):
        year = period.this_year
        weekly = max_(person("childcare_hours_per_week", year), 0)
        # A sibling's weekly input can suppress the shared days-based formula.
        days = max_(person("childcare_days_per_week", year), 0)
        daily = days * max_(person("childcare_hours_per_day", year), 0)
        return where(weekly > 0, weekly, daily)
