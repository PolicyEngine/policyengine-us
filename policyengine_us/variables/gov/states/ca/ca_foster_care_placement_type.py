from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.infant_supplement._birth_month import (
    born_child_count,
    unborn_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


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
    NOT_STATED = "Placement not stated"


class ca_foster_care_placement_type(Variable):
    value_type = Enum
    possible_values = CaFosterCarePlacementType
    default_value = CaFosterCarePlacementType.NOT_STATED
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    label = "California foster care placement or assistance program"
    documentation = (
        "An entered placement takes precedence over the older foster care "
        "and group home flags and a directly entered dependent status when "
        "determining which programs qualify. NONE reports no placement. "
        "A blank (NOT_STATED) uses this person's foster care and group home "
        "answers for each pregnancy month, regardless of infant custody. "
        "For the infant supplement, if two parents, one with a placement other "
        "than NONE, each have a born child this month, the blank "
        "counts as NONE unless parent IDs account for all children reported "
        "by these parents. Enter each child's parent IDs and identify the "
        "primary custodian for a shared child. For each born child shared "
        "with a parent with a stated placement, the parent leaving placement "
        "blank must have custody, the other parent must report no plan, and "
        "the one-payment rule must apply. A residential placement does "
        "not override another parent's flags for separate linked children. "
        "CFL 16/17-07, page 1, sets the Kin-GAP rate outside group homes "
        "at $900. Applying the July 2026 family rate to Kin-GAP is inferred. "
        "Neither emergency program nor adoption assistance appears in "
        "WIC 11465(a) or the CDSS letters as eligible for the infant supplement."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11465.",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/CFLs/2022/21-22_74.pdf#page=3",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2026/26-44.pdf#page=5",
    )

    def formula(person, period, parameters):
        return placement_from_flags(person, period)


def placement_from_flags(person, period):
    placement = CaFosterCarePlacementType
    foster = person("is_in_foster_care", period)
    group = person("is_in_foster_care_group_home", period)
    return select(
        [foster & group, foster],
        [placement.STRTP, placement.FOSTER_FAMILY_HOME],
        default=placement.NONE,
    )


def effective_placement(person, period, parameters, *, infant=True):
    """Resolve blank rows when an input replaces the formula for the array."""
    placement = person("ca_foster_care_placement_type", period)
    types = placement.possible_values
    missing = placement == types.NOT_STATED
    if missing.any():
        placement = placement.copy()
        inferred = types.encode(placement_from_flags(person, period))
        if not infant:
            placement[missing] = inferred[missing]
            return placement
        unborn = unborn_children(person, period, parameters)
        parent = born_child_count(person, period, unborn) > 0
        entered = parent & ~missing & (placement != types.NONE)
        mixed = missing & parent & person.household.any(entered)

        reported = person("own_children_in_household", period.this_year)
        incomplete = reported > linked_child_count(person, period.this_year)
        unresolved = incomplete | person.household.any(entered & incomplete)

        # Check each shared child against the particular entered co-parent.
        first, second = co_resident_parent_indices(person, period.this_year)
        linked = ~unborn & (first >= 0) & (second >= 0)
        custody = person("ca_infant_supplement_primary_custody_parent_id", period)
        ids = person("person_id", period.this_year)
        plans = person("ca_infant_supplement_plan_children", period)
        p = parameters(period).gov.states.ca.cdss.infant_supplement
        for blank, other in ((first, second), (second, first)):
            shared = linked & mixed[blank] & entered[other]
            settled = (
                p.one_payment_per_child & (custody == ids[blank]) & (plans[other] == 0)
            )
            unresolved[blank[shared & ~settled]] = True

        # NONE can qualify through direct dependent status. Keep an
        # unresolved infant claim distinct from that explicit placement.
        inferred[mixed & unresolved] = types.NOT_STATED.index
        placement[missing] = inferred[missing]
    return placement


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


def is_residential(person, period, parameters, *, infant=True):
    placement = effective_placement(person, period, parameters, infant=infant)
    types = placement.possible_values
    # Legacy callers can supply eligibility and the group flag directly
    # without setting is_in_foster_care.
    legacy_group = (placement == types.NONE) & person(
        "is_in_foster_care_group_home", period
    )
    return (placement == types.GROUP_HOME) | (placement == types.STRTP) | legacy_group
