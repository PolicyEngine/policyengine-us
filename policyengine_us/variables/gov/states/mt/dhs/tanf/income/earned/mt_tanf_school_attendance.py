from policyengine_us.model_api import *


class MTTANFSchoolAttendance(Enum):
    USE_ANNUAL = "Use annual school attendance inputs"
    NONE = "No elementary or high school attendance"
    ATTENDING = "Elementary school or part-time high school attendance"
    FULL_TIME_HIGH_SCHOOL = "Full-time high school attendance"


class mt_tanf_school_attendance(Variable):
    value_type = Enum
    possible_values = MTTANFSchoolAttendance
    default_value = MTTANFSchoolAttendance.USE_ANNUAL
    entity = Person
    label = "Elementary or high school attendance for Montana TANF"
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    defined_for = StateCode.MT
    reference = (
        "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.103",
        "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.415",
    )
