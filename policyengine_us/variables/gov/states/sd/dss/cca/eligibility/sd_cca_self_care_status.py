from policyengine_us.model_api import *


class SDCCASelfCareStatus(Enum):
    NOT_STATED = "Not stated"
    CAPABLE = "Capable of self-care"
    INCAPABLE = "Incapable of self-care"


class sd_cca_self_care_status(Variable):
    value_type = Enum
    possible_values = SDCCASelfCareStatus
    default_value = SDCCASelfCareStatus.NOT_STATED
    entity = Person
    label = "South Dakota CCA ability to care for oneself"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/Rules/Administrative/67:47:01:03"
