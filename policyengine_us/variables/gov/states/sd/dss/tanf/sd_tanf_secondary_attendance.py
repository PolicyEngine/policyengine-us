from policyengine_us.model_api import *


class SdTanfSecondaryAttendance(Enum):
    UNKNOWN = "Unknown"
    FULL_TIME = "Full-time secondary school"
    NOT_FULL_TIME = "Not full-time in secondary school"


class sd_tanf_secondary_attendance(Variable):
    value_type = Enum
    possible_values = SdTanfSecondaryAttendance
    default_value = SdTanfSecondaryAttendance.UNKNOWN
    entity = Person
    label = "South Dakota TANF secondary school attendance"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html"
