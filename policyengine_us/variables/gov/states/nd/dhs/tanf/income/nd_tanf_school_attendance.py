from policyengine_us.model_api import *


class NdTanfSchoolAttendance(Enum):
    UNKNOWN = "Unknown"
    FULL_TIME = "Full time"
    NOT_FULL_TIME = "Part time or not enrolled"


class nd_tanf_school_attendance(Variable):
    value_type = Enum
    possible_values = NdTanfSchoolAttendance
    default_value = NdTanfSchoolAttendance.UNKNOWN
    entity = Person
    label = "Elementary or high school attendance for North Dakota TANF"
    documentation = "Enrollment in elementary, high school, or equivalent training in the benefit month."
    definition_period = MONTH
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=33"
    defined_for = StateCode.ND
