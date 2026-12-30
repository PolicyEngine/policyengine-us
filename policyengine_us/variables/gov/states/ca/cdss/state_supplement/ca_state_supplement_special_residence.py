from policyengine_us.model_api import *


class CAStateSupplementSpecialResidence(Enum):
    OTHER = "No special California residence reported"
    CERTIFIED_NONMEDICAL_HOME = "Home approved for nonmedical care and supervision"
    UNLICENSED_PRIVATE_MEDICAL_FACILITY = (
        "Private medical facility neither state licensed nor Medicaid certified"
    )
    PUBLIC_EMERGENCY_SHELTER = "Publicly operated emergency shelter for the full month"


class ca_state_supplement_special_residence(Variable):
    value_type = Enum
    entity = Person
    label = "California state supplement special residence"
    definition_period = MONTH
    possible_values = CAStateSupplementSpecialResidence
    default_value = CAStateSupplementSpecialResidence.OTHER
    defined_for = StateCode.CA
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415049#b1",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058#b1",
    )
    documentation = """
    Use CERTIFIED_NONMEDICAL_HOME for a qualifying home placement under
    SSA code B, including an approved relative or guardian placement.
    Kinship alone does not establish a need for care or supervision.
    Code Z applies to a private medical facility only if it lacks both
    a state license and Title XIX certification, or to a full month
    in a publicly operated emergency shelter.
    """
