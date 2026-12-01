from policyengine_us.model_api import *


class AlTanfSpecifiedRelativeStatus(Enum):
    UNKNOWN = "Unknown"
    LIVES_WITH_RELATIVE = "Lives with a specified relative"
    DOES_NOT_LIVE_WITH_RELATIVE = "Does not live with a specified relative"


class al_tanf_specified_relative_status(Variable):
    value_type = Enum
    possible_values = AlTanfSpecifiedRelativeStatus
    default_value = AlTanfSpecifiedRelativeStatus.UNKNOWN
    entity = Person
    definition_period = MONTH
    label = "Child's specified-relative living arrangement for Alabama TANF"
    documentation = (
        "Enter the living arrangement when known, including approved temporary "
        "absences. When unknown, parent IDs identify co-resident parents. "
        "Without parent IDs for the child, another adult in the same SPM unit "
        "serves as a proxy for a specified relative."
    )
    reference = "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=18"
