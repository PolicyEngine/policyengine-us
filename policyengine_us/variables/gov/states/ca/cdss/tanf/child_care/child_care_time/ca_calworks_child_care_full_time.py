from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time._care_schedule import (
    billed_time_category,
    care_schedule,
    certified_hours,
    reports_no_care,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class ca_calworks_child_care_full_time(Variable):
    value_type = bool
    entity = Person
    label = "Whether a child is classified as receiving full-time care for CalWORKs Child Care"
    documentation = (
        "Daily care counts as full-time and hourly care as part-time. Weekly and "
        "monthly care follow the child's hours of care a week. The days and hours "
        "entered stand for the certified schedule, which the state goes by. Stage "
        "One care with no hours entered is full-time from July 2020 through June "
        "2028 unless ca_calworks_child_care_requests_part_time is entered. In "
        "the other programs, a child with no hours entered counts as part-time."
    )
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/CCBs/2024/CCB_24-04.pdf#page=3",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2019/19-99.pdf#page=5",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/CCBs/2025/CCB_25-24E.pdf#page=4",
    )

    def formula(person, period, parameters):
        return calculated_full_time(person, period, parameters)


def calculated_full_time(person, period, parameters):
    category = billed_time_category(person, period, parameters)
    hours, full_time = certified_hours(person, period, parameters, category)
    schedule = care_schedule(person, period, parameters)
    # The rule covers one day of July 2028, so read it on the month's last day.
    month_end = parameters(period.stop).gov.states.ca.cdss.tanf.child_care
    if month_end.child_care_time.stage_one.paid_by_certified_hours:
        # The state authorizes full-time Stage One care unless the family asks
        # for part-time care, and pays for the authorized hours.
        stage_one = person.spm_unit("ca_calworks_child_care_eligible", period.this_year)
        full_time |= (
            ((hours == 0) | schedule.fewest_hours)
            & stage_one
            & person("ca_calworks_child_care_child_age_eligible", period.this_year)
            & ~person("ca_calworks_child_care_requests_part_time", period)
            & ~reports_no_care(person, period)
            & ~schedule.mixed_years
        )
    # Daily care is always full-time, and hourly care never is.
    return where(category == "HOURLY", False, full_time | (category == "DAILY"))


def child_full_time(person, period, parameters):
    """The full-time status entered for each child, or the calculated one.

    When it is entered for one child, Core gives the others False and skips the
    formula.
    """
    name = "ca_calworks_child_care_full_time"
    full_time = person(name, period)
    entered = reported(person, name, period)
    if entered.all() or not entered.any():
        return full_time
    calculated = calculated_full_time(person, period, parameters)
    return where(entered | full_time, full_time, calculated)
