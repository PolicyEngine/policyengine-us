from policyengine_us.model_api import *


class SDTANFSchoolAttendance(Enum):
    BELOW_HALF_TIME = "Below half time or attendance unspecified"
    AT_LEAST_HALF_TIME = "At least half time, other than full-time secondary school"
    FULL_TIME_SECONDARY = "Full-time secondary school"


class sd_tanf_school_attendance(Variable):
    value_type = Enum
    entity = Person
    possible_values = SDTANFSchoolAttendance
    default_value = SDTANFSchoolAttendance.BELOW_HALF_TIME
    definition_period = MONTH
    label = "South Dakota TANF school attendance"
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A03.html",
    )

    def formula(person, period, parameters):
        return person.filled_array(SDTANFSchoolAttendance.BELOW_HALF_TIME)
