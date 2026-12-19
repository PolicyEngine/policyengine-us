from policyengine_us.model_api import *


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
    label = "Vermont CCFAP primary caretaker"
    documentation = (
        "Uses reported CCFAP caretaker status when available and modeled parent "
        "status otherwise. Report legal guardians, foster parents, and other "
        "caretakers whose roles are missing from the modeled parent links."
    )
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=5",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1110-Income-Eligibility-and-Household-Size.pdf#page=3",
    )

    def formula(person, period, parameters):
        status = person("vt_ccfap_primary_caretaker_status", period)
        return where(
            status == VTCCFAPPrimaryCaretakerStatus.UNSPECIFIED,
            person("is_parent", period.this_year),
            status == VTCCFAPPrimaryCaretakerStatus.PRIMARY_CARETAKER,
        )
