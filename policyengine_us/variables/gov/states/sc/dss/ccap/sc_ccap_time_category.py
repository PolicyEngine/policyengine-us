from policyengine_us.model_api import *
from policyengine_us.tools.childcare import DAYS_IN_WEEK


class SCCCAPTimeCategory(Enum):
    HALF_TIME = "Half Time"
    FULL_TIME = "Full Time"


class sc_ccap_time_category(Variable):
    value_type = Enum
    entity = Person
    possible_values = SCCCAPTimeCategory
    default_value = SCCCAPTimeCategory.FULL_TIME
    definition_period = MONTH
    label = "South Carolina CCAP care schedule category"
    defined_for = StateCode.SC
    reference = "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=204"

    def formula(person, period, parameters):
        hours = person("sc_ccap_weekly_care_hours", period)
        protected_hours = person("sc_ccap_protected_care_hours", period)
        hours = where(protected_hours > 0, max_(hours, protected_hours), hours)
        # Keep the state's schedule and protected hours. With neither,
        # even seven care days may leave a child below full time.
        daily_hours = person("childcare_hours_per_day", period.this_year)
        hours = where(hours > 0, hours, daily_hours * DAYS_IN_WEEK)
        p = parameters(period).gov.states.sc.dss.ccap.time_category
        # Unknown hours retain full-time pricing, subject to Head Start below.
        standard_category = where(
            hours == 0, SCCCAPTimeCategory.FULL_TIME, p.hours.calc(hours)
        )
        # Per Section 2.15, Head Start children are paid part-time
        # while enrolled to extend the Head Start day.
        is_head_start = person("is_enrolled_in_head_start", period.this_year)
        return where(
            is_head_start,
            SCCCAPTimeCategory.HALF_TIME,
            standard_category,
        )
