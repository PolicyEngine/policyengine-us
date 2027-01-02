from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_child_age_category import (
    _age_in_months,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_reported_hours_apply import (
    reported_hours_apply,
)


class NHCCAPServiceLevel(Enum):
    FULL_TIME = "Full-time"
    HALF_TIME = "Half-time"
    PART_TIME = "Part-time"


def _level_at_age(person, period, parameters, age_months):
    p = parameters(period).gov.states.nh.dhhs.ccap.service_level
    activity_level = nh_ccap_service_level.formula(person, period, parameters)
    # He-C 6910.03(z): in summer vacation, an older child whose parents take
    # part full-time returns to full-time service. An override for another
    # school vacation can be supplied as the month's service level.
    month = period.start.month
    is_summer = (month >= p.full_time_override.start_month) & (
        month <= p.full_time_override.end_month
    )
    has_full_time_override = (
        is_summer
        & (age_months >= p.full_time_override.min_age_months)
        & person.spm_unit.project(
            reported_hours_apply(person.spm_unit.reference_entity, period, parameters)
        )
    )
    # He-C 6910.16(e): half-time service from age six without the override.
    receives_half_time = (
        person("nh_ccap_eligible_child", period)
        & (age_months >= p.school_age_minimum * MONTHS_IN_YEAR)
        & (activity_level == NHCCAPServiceLevel.FULL_TIME.index)
        & ~has_full_time_override
    )
    return where(receives_half_time, NHCCAPServiceLevel.HALF_TIME.index, activity_level)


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
        age_months = _age_in_months(person, period, parameters)
        return _level_at_age(person, period, parameters, age_months)
