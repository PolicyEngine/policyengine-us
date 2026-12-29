from policyengine_us.model_api import *


class CaFosterCarePlacementType(Enum):
    NONE = "No qualifying placement"
    FOSTER_FAMILY_HOME = "Foster family home"
    APPROVED_RELATIVE_CAREGIVER = "Approved Relative Caregiver program"
    FOSTER_FAMILY_AGENCY = "Foster family agency"
    WHOLE_FAMILY_FOSTER_HOME = "Whole family foster home"
    TRANSITIONAL_HOUSING = "Transitional housing"
    SUPERVISED_INDEPENDENT_LIVING = "Supervised independent living placement"
    NONRELATED_LEGAL_GUARDIAN = "Nonrelated legal guardian receiving AFDC-FC"
    GROUP_HOME = "Group home"
    STRTP = "Short-term residential therapeutic program"
    KIN_GAP = "Kin-GAP"
    KIN_GAP_WHOLE_FAMILY_FOSTER_HOME = (
        "Kin-GAP immediately following a whole family foster home"
    )
    EMERGENCY_CAREGIVER = "Emergency caregiver"
    EMERGENCY_ASSISTANCE = "Emergency assistance"
    ADOPTION_ASSISTANCE = "Adoption assistance"


class ca_foster_care_placement_type(Variable):
    value_type = Enum
    possible_values = CaFosterCarePlacementType
    default_value = CaFosterCarePlacementType.NONE
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    label = "California foster care placement or assistance program"
    documentation = (
        "An entered placement takes precedence over the older foster care "
        "and group home flags and a directly entered dependent status when "
        "determining which programs qualify. Kin-GAP uses the family "
        "rate by inference because CDSS lists no separate infant rate. "
        "Neither emergency program nor adoption assistance appears in "
        "WIC 11465(a) or the CDSS letters as eligible for the infant supplement."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11465.",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/CFLs/2022/21-22_74.pdf#page=3",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2026/26-44.pdf#page=5",
    )

    def formula(person, period, parameters):
        placement = CaFosterCarePlacementType
        foster = person("is_in_foster_care", period)
        group = person("is_in_foster_care_group_home", period)
        return select(
            [foster & group, foster],
            [placement.STRTP, placement.FOSTER_FAMILY_HOME],
            default=placement.NONE,
        )


def is_afdc_fc(placement):
    types = placement.possible_values
    return (
        (placement == types.FOSTER_FAMILY_HOME)
        | (placement == types.FOSTER_FAMILY_AGENCY)
        | (placement == types.WHOLE_FAMILY_FOSTER_HOME)
        | (placement == types.TRANSITIONAL_HOUSING)
        | (placement == types.SUPERVISED_INDEPENDENT_LIVING)
        | (placement == types.NONRELATED_LEGAL_GUARDIAN)
        | (placement == types.GROUP_HOME)
        | (placement == types.STRTP)
    )


def allows_dependent_payment(placement, arc_eligible):
    types = placement.possible_values
    return (
        is_afdc_fc(placement)
        | ((placement == types.APPROVED_RELATIVE_CAREGIVER) & arc_eligible)
        | (placement == types.NONE)
    )


def is_residential(person, period):
    placement = person("ca_foster_care_placement_type", period)
    types = placement.possible_values
    # Legacy callers can supply eligibility and the group flag directly
    # without setting is_in_foster_care.
    legacy_group = (placement == types.NONE) & person(
        "is_in_foster_care_group_home", period
    )
    return (placement == types.GROUP_HOME) | (placement == types.STRTP) | legacy_group
