from policyengine_us.model_api import *


class NHCCAPCaretakerRelativeStatus(Enum):
    UNKNOWN = "Not entered"
    EXCLUDED = "Qualifies for the caretaker relative income exclusion"
    NOT_EXCLUDED = "Does not qualify for the caretaker relative income exclusion"


class nh_ccap_caretaker_relative_status(Variable):
    value_type = Enum
    entity = Person
    possible_values = NHCCAPCaretakerRelativeStatus
    default_value = NHCCAPCaretakerRelativeStatus.UNKNOWN
    definition_period = YEAR
    defined_for = StateCode.NH
    label = "New Hampshire child care scholarship caretaker relative exclusion"
    documentation = (
        "Enter EXCLUDED only for a nonparent caretaker relative meeting "
        "He-C 6910.06(c)(5). A pupil's specified relative status alone does "
        "not establish this exclusion."
    )
    reference = "https://gc.nh.gov/rules/state_agencies/he-c6900.html"
