from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_enrollment_status import (
    NHCCAPEnrollmentStatus,
)


class nh_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for New Hampshire Child Care Scholarship Program"
    definition_period = MONTH
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula(person, period, parameters):
        # He-C 6910.07 has no standalone court-supervision age exception.
        # The separate DCYF pathway in He-C 6912.09 requires an open case
        # and approved protective/special needs, not just court status.
        p = parameters(period).gov.states.nh.dhhs.ccap.eligibility
        age = person("age_in_month", period)
        is_disabled = person("is_disabled", period.this_year)
        age_limit = where(is_disabled, p.disabled_child_age_limit, p.child_age_limit)
        age_eligible = age < age_limit
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        immigration_eligible = person(
            "nh_ccap_immigration_status_eligible_person", period
        )
        return age_eligible & is_dependent & immigration_eligible

    def formula_2024_04_30(person, period, parameters):
        # He-C 6910.07(b)(4) and 6910.09(i). Unknown leaves eligibility
        # unchanged. The payment calculation separately checks for a bill.
        eligible = nh_ccap_eligible_child.formula(person, period, parameters)
        status = person("nh_ccap_enrollment_status", period)
        return eligible & (status != NHCCAPEnrollmentStatus.UNLINKED)
