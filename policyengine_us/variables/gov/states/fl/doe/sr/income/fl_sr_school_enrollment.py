from policyengine_us.model_api import *


class FLSRSchoolEnrollment(Enum):
    NONE = "No confirmed current school enrollment"
    HIGH_SCHOOL = "Enrolled in high school"
    OTHER_SCHOOL = "Enrolled in another school"


class fl_sr_school_enrollment(Variable):
    value_type = Enum
    possible_values = FLSRSchoolEnrollment
    default_value = FLSRSchoolEnrollment.NONE
    entity = Person
    definition_period = MONTH
    label = "Current school enrollment for Florida School Readiness"
    defined_for = StateCode.FL
    reference = "https://www.flsenate.gov/laws/statutes/2025/1002.81"
