from policyengine_us.model_api import *


class NHCCAPServiceLevel(Enum):
    FULL_TIME = "Full-time"
    HALF_TIME = "Half-time"
    PART_TIME = "Part-time"


class nh_ccap_service_level(Variable):
    value_type = Enum
    entity = Person
    possible_values = NHCCAPServiceLevel
    default_value = NHCCAPServiceLevel.FULL_TIME
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "New Hampshire Child Care Scholarship Program service level"
    reference = (
        "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html",
        "https://www.dhhs.nh.gov/sites/g/files/ehbemt476/files/documents2/bcdhsc-form-2533.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.service_level
        authorized_hours = person.spm_unit("nh_ccap_authorized_activity_hours", period)
        return p.authorized_hours.calc(authorized_hours)

    def formula_2024_04_30(person, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.service_level
        activity_level = nh_ccap_service_level.formula(person, period, parameters)
        is_school_age = person("age_in_month", period) >= p.school_age_minimum
        eligible_child = person("nh_ccap_eligible_child", period)
        # An authorized vacation override can be supplied as the service level.
        receives_half_time = (
            eligible_child
            & is_school_age
            & (activity_level == NHCCAPServiceLevel.FULL_TIME.index)
        )
        return where(
            receives_half_time, NHCCAPServiceLevel.HALF_TIME.index, activity_level
        )
