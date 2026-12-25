from policyengine_us.model_api import *


class OrTanfCaretakerRelativeStatus(Enum):
    UNKNOWN = "Unknown"
    CARETAKER = "Caretaker relative"
    NOT_CARETAKER = "Not a caretaker relative"


class or_tanf_caretaker_relative_status(Variable):
    value_type = Enum
    possible_values = OrTanfCaretakerRelativeStatus
    default_value = OrTanfCaretakerRelativeStatus.UNKNOWN
    entity = Person
    label = "Oregon TANF caretaker relative status"
    documentation = (
        "Whether the person is a relative with primary responsibility for a "
        "dependent child in their household."
    )
    definition_period = MONTH
    reference = "https://ch461rules.odhs.oregon.gov/rules/461-001-0000.pdf#page=3"
    defined_for = StateCode.OR
