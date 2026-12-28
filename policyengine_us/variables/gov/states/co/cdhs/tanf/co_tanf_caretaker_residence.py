from policyengine_us.model_api import *


class CoTanfCaretakerResidence(Enum):
    UNKNOWN = "Unknown"
    YES = "Lives with a parent or recognized caretaker"
    NO = "No resident caretaker"


class co_tanf_caretaker_residence(Variable):
    value_type = Enum
    possible_values = CoTanfCaretakerResidence
    default_value = CoTanfCaretakerResidence.UNKNOWN
    entity = Person
    label = "Colorado Works student residence with a caretaker"
    definition_period = YEAR
    defined_for = StateCode.CO
    documentation = "Report whether the student lives with a parent or responsible non-parent caretaker. Unknown uses parent links or an adult proxy."
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=6"
