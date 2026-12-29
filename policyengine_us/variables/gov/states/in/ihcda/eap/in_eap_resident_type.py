from policyengine_us.model_api import *


class INEAPResidentType(Enum):
    NOT_STATED = "Not stated"
    MEMBER = "Household member, including a roommate"
    BOARDER = "Boarder renting a defined space"
    EXCHANGE_STUDENT = "Foreign exchange student"
    FOSTER_CHILD = "Foster child of any age"
    GUEST = "Guest staying for under three months"


class in_eap_resident_type(Variable):
    value_type = Enum
    possible_values = INEAPResidentType
    default_value = INEAPResidentType.NOT_STATED
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.IN
    label = "Resident type for Indiana EAP"
    documentation = (
        "From PY2021, Indiana excludes exchange students, foster children and "
        "guests staying under three months. It also excludes boarders from "
        "PY2021 through PY2025. If omitted, the model estimates membership "
        "from other inputs."
    )
    reference = (
        # Sections 3.2 and 3.3.
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2025-2024.07.31.pdf#page=19",
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=23",
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=21",
    )
