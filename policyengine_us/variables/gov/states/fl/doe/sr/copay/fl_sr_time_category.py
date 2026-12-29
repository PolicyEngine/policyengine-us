from policyengine_us.model_api import *
from policyengine_us.tools.childcare import childcare_hours_for_daily_schedule


class FLSRTimeCategory(Enum):
    FULL_TIME = "Full Time"
    PART_TIME = "Part Time"


class fl_sr_time_category(Variable):
    value_type = Enum
    entity = Person
    possible_values = FLSRTimeCategory
    default_value = FLSRTimeCategory.FULL_TIME
    definition_period = MONTH
    label = "Florida School Readiness authorized care time category"
    documentation = (
        "Full time from 6 hours of care a day. Without hours, a school-age "
        "child's care is part time and a younger child's full time. For "
        "full-time care in a summer month, enter this variable for that month."
    )
    defined_for = StateCode.FL
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2025/1002.81",
        "https://flrules.org/gateway/RuleNo.asp?ID=6M-4.400",
        "https://flrules.org/gateway/RuleNo.asp?ID=6M-4.500",
    )

    def formula(person, period, parameters):
        # Fla. Stat. 1002.81(9): full-time care is "at least 6 hours ... within a
        # 24-hour period"; 1002.81(11): part-time care is less than 6 hours within
        # a 24-hour period. This is a DAILY measure, not weekly -- e.g. 4 days x
        # 6 hours is full-time even though it is only 24 hours/week.
        p = parameters(period).gov.states.fl.doe.sr.copay
        # Zero is also the input default for unknown hours. A younger child gets
        # full-time pricing. A school-age child's care is part time in the
        # school year, and full time in a break only if authorized (Rules
        # 6M-4.400(2)(b) and 6M-4.500(3)(c)), which needs an entry.
        care_level = person("fl_sr_care_level", period)
        school_age = (care_level == care_level.possible_values.SCHOOL_AGE) & person(
            "is_fl_sr_age_eligible", period
        )
        hours = childcare_hours_for_daily_schedule(
            person, period, require_days=school_age
        )
        return where(
            ((hours == 0) & ~school_age) | (hours >= p.full_time_hours_threshold),
            FLSRTimeCategory.FULL_TIME,
            FLSRTimeCategory.PART_TIME,
        )
