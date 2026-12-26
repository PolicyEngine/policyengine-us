from policyengine_us.model_api import *


class CoTanfSecondaryAttendance(Enum):
    UNKNOWN = "Unknown"
    FULL_TIME = "Full-time secondary program"
    PART_TIME = "Part-time secondary program"


class co_tanf_secondary_attendance(Variable):
    value_type = Enum
    possible_values = CoTanfSecondaryAttendance
    default_value = CoTanfSecondaryAttendance.UNKNOWN
    entity = Person
    label = "Colorado Works secondary program attendance intensity"
    definition_period = YEAR
    defined_for = StateCode.CO
    documentation = "For dual enrollment, report the secondary program separately. College attendance alone cannot establish full-time secondary status."
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=6"
