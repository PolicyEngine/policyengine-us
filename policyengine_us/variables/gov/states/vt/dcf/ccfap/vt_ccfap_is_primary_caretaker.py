from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class VTCCFAPPrimaryCaretakerStatus(Enum):
    UNSPECIFIED = "Infer from parent links"
    PRIMARY_CARETAKER = "Primary caretaker"
    NOT_PRIMARY_CARETAKER = "Not a primary caretaker"


_STATUS_GUIDANCE = (
    "Reported status decides who needs a service need only when a single "
    "child lives in the home. Every other resident under 18 counts as a "
    "child too, also one who stays home, unless reported as a primary "
    "caretaker. With more children, enter both parent IDs of each child or "
    "own_children_in_household. A monthly entry applies until a later entry, "
    "so enter each month that differs. Under CCFAP Regulations I B 22, a "
    "resident biological or adoptive parent is a primary caretaker. Use "
    "'Not a primary caretaker' for someone such as a grandparent who only "
    "claims the child on a tax return."
)


class vt_ccfap_primary_caretaker_status(Variable):
    value_type = Enum
    possible_values = VTCCFAPPrimaryCaretakerStatus
    default_value = VTCCFAPPrimaryCaretakerStatus.UNSPECIFIED
    entity = Person
    definition_period = MONTH
    label = "Reported Vermont CCFAP primary caretaker status"
    documentation = _STATUS_GUIDANCE


class vt_ccfap_is_primary_caretaker(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Calculated Vermont CCFAP primary caretaker status"
    documentation = (
        "Enter vt_ccfap_primary_caretaker_status for the service month to "
        "identify a guardian, foster parent or other caretaker, or to rule "
        "out a claimant. Otherwise the result uses modeled parent status. "
        + _STATUS_GUIDANCE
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
