from policyengine_us.model_api import *


class NHCCAPEnrollmentStatus(Enum):
    UNKNOWN = "Provider link is unknown"
    LINKED = "Enrolled with a linked scholarship provider"
    UNLINKED = "No linked scholarship provider"


class nh_ccap_enrollment_status(Variable):
    value_type = Enum
    entity = Person
    possible_values = NHCCAPEnrollmentStatus
    default_value = NHCCAPEnrollmentStatus.UNKNOWN
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "New Hampshire child care scholarship provider enrollment status"
    documentation = (
        "Supply whether the child is enrolled with a linked scholarship provider "
        "for the month. When the link is unknown, a positive child care bill "
        "approximates enrollment."
    )
    reference = "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html"
