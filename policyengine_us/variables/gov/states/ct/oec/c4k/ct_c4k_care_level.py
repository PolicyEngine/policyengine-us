from policyengine_us.model_api import *


class CTC4KCareLevel(Enum):
    FULL_TIME_PLUS = "Full-Time Plus (51-65 hrs/wk)"
    FULL_TIME = "Full-Time (35-50 hrs/wk)"
    HALF_TIME = "Half-Time (16-34 hrs/wk)"
    QUARTER_TIME = "Quarter-Time (1-15 hrs/wk)"


class ct_c4k_care_level(Variable):
    value_type = Enum
    entity = Person
    possible_values = CTC4KCareLevel
    default_value = CTC4KCareLevel.FULL_TIME
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Connecticut Care 4 Kids care level"
    reference = "https://www.ctoec.org/care-4-kids-regulations/#rates"

    def formula(person, period, parameters):
        requested_hours = person("childcare_hours_per_week", period.this_year)
        available_hours = person(
            "ct_c4k_second_parent_available_hours_per_week", period
        )
        full_availability = person("ct_c4k_has_available_second_parent", period)
        covered_hours = where(
            full_availability, requested_hours, max_(available_hours, 0)
        )
        preserve_care = person("ct_c4k_preserve_certified_care", period)
        authorized_hours = max_(
            requested_hours - where(preserve_care, 0, covered_hours), 0
        )
        p = parameters(period).gov.states.ct.oec.c4k.care_level
        return p.calc(authorized_hours)
