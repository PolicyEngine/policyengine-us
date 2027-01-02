from policyengine_us.model_api import *


class SDCCAGraduationExpected(Enum):
    NOT_STATED = "Not stated"
    YES = "Expected to graduate"
    NO = "Not expected to graduate"


class sd_cca_graduation_expected(Variable):
    value_type = Enum
    possible_values = SDCCAGraduationExpected
    default_value = SDCCAGraduationExpected.NOT_STATED
    entity = Person
    label = "South Dakota CCA expected graduation"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/Rules/Administrative/67:47:01:03"
