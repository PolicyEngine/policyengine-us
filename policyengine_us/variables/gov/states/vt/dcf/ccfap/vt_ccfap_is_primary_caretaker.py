from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class VTCCFAPPrimaryCaretakerStatus(Enum):
    UNSPECIFIED = "Infer from parent links"
    PRIMARY_CARETAKER = "Primary caretaker"
    NOT_PRIMARY_CARETAKER = "Not a primary caretaker"


class vt_ccfap_primary_caretaker_status(Variable):
    value_type = Enum
    possible_values = VTCCFAPPrimaryCaretakerStatus
    default_value = VTCCFAPPrimaryCaretakerStatus.UNSPECIFIED
    entity = Person
    definition_period = MONTH
    label = "Reported Vermont CCFAP primary caretaker status"
    documentation = (
        "Report the caretaker status when it is known. If unspecified, "
        "the program uses modeled parent status."
    )


class vt_ccfap_is_primary_caretaker(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Calculated Vermont CCFAP primary caretaker status"
    documentation = (
        "Enter vt_ccfap_primary_caretaker_status for the service month to "
        "identify a guardian, foster parent or other caretaker, or to rule "
        "out a claimant. Otherwise the result uses modeled parent status."
    )
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=5",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1110-Income-Eligibility-and-Household-Size.pdf#page=3",
    )

    def formula(person, period, parameters):
        year = period.this_year
        status = person("vt_ccfap_primary_caretaker_status", period)
        # One is_parent input anywhere gives everyone without one False, so a
        # person's own child count and the children's parent ids count too.
        is_parent = (
            person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        return where(
            status == VTCCFAPPrimaryCaretakerStatus.UNSPECIFIED,
            is_parent,
            status == VTCCFAPPrimaryCaretakerStatus.PRIMARY_CARETAKER,
        )
