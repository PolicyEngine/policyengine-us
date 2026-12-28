from policyengine_us.model_api import *


class CoTanfStudentEmployment(Enum):
    UNKNOWN = "Unknown"
    FULL_TIME = "Employed full time"
    NOT_FULL_TIME = "Part-time or not employed"


class co_tanf_student_employment(Variable):
    value_type = Enum
    possible_values = CoTanfStudentEmployment
    default_value = CoTanfStudentEmployment.UNKNOWN
    entity = Person
    label = "Colorado Works student employment status"
    definition_period = YEAR
    defined_for = StateCode.CO
    documentation = "Use known employment status in the payment period. Unknown status uses positive usual weekly hours as a proxy."
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=49"
