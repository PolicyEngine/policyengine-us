from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class MECCAPTimeCategory(Enum):
    FULL_TIME = "Full Time"
    PART_TIME = "Part Time"
    HALF_TIME = "Half Time"
    QUARTER_TIME = "Quarter Time"


def weekly_care_hours(person, year):
    """A person's weekly hours as entered, else the daily hours times the days.

    An entry of weekly hours for anybody sets everybody without one to zero.
    """
    name = "childcare_hours_per_week"
    weekly = person(name, year)
    per_day = person("childcare_hours_per_day", year)
    scheduled = per_day * person("childcare_days_per_week", year)
    return where(reported(person, name, year) | (weekly > 0), weekly, scheduled)


class me_ccap_time_category(Variable):
    value_type = Enum
    entity = Person
    possible_values = MECCAPTimeCategory
    default_value = MECCAPTimeCategory.PART_TIME
    definition_period = MONTH
    defined_for = StateCode.ME
    label = "Maine CCAP time category"
    reference = (
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=28",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/July%206%202024%20Market%20Rates_5_0.pdf",
    )

    def formula(person, period, parameters):
        return category_from_hours(person, period, parameters)


def category_from_hours(person, period, parameters):
    hours = weekly_care_hours(person, period.this_year)
    p = parameters(period).gov.states.me.dhhs.ccap.hours
    if p.uses_simplified_time:
        return where(
            hours >= p.full_time_threshold,
            MECCAPTimeCategory.FULL_TIME,
            MECCAPTimeCategory.PART_TIME,
        )
    return select(
        [
            hours >= p.full_time_threshold,
            hours >= p.part_time_threshold,
            hours >= p.half_time_threshold,
        ],
        [
            MECCAPTimeCategory.FULL_TIME,
            MECCAPTimeCategory.PART_TIME,
            MECCAPTimeCategory.HALF_TIME,
        ],
        default=MECCAPTimeCategory.QUARTER_TIME,
    )
