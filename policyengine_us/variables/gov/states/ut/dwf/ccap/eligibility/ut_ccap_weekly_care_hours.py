from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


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
        "for that child. Enter hours for every child in paid care. With a family "
        "bill, enter a zero charge (pre_subsidy_childcare_expenses) for each "
        "child in free care, including an uncovered teenager in a free club. "
        "Otherwise the teenager's hours can assign the bill to that child."
    )
    reference = "https://jobs.utah.gov/Infosource/eligibilitymanual/600_Issuances_and_Payments/620-1_Needs_Test_-_ESCC.htm"

    def formula(person, period, parameters):
        return schedule_hours(person, period.this_year)


def schedule_hours(person, year):
    weekly = max_(person("childcare_hours_per_week", year), 0)
    # A sibling's weekly input can suppress the shared days-based formula.
    days = max_(person("childcare_days_per_week", year), 0)
    daily = days * max_(person("childcare_hours_per_day", year), 0)
    return where(weekly > 0, weekly, daily)


def own_care_hours(person, period, settled=False):
    """The child's Utah hours, whatever another family enters.

    Once anyone enters ut_ccap_weekly_care_hours, Core answers zero for
    everyone who leaves it out. Their care schedule still counts, except
    for the settled: the family's answers say who of them is in paid care.
    """
    name = "ut_ccap_weekly_care_hours"
    hours = person(name, period)
    answered = reported(person, name, period) | (hours > 0) | settled
    return where(answered, hours, schedule_hours(person, period.this_year))
