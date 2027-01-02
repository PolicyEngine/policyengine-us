from policyengine_us.model_api import *


class HICCAPFosterPlacement(Enum):
    UNKNOWN = "Placement not reported"
    PLACED = "Foster child in this home"
    NOT_PLACED = "Not a foster child in this home"


class hi_ccap_foster_placement(Variable):
    value_type = Enum
    possible_values = HICCAPFosterPlacement
    default_value = HICCAPFosterPlacement.UNKNOWN
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.HI
    label = "Hawaii CCAP foster placement in the caretaker's home"
    documentation = (
        "Report the child's placement with the licensed caretaker. If unknown, "
        "Hawaii CCAP uses protective services as a proxy for foster placement."
    )
    reference = "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=19"
