from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
    possible_parent,
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_is_parent import (
    OwnEntries,
)
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_earned_income import (
    sum_monthly_income,
)


class MSCCPPFamilyRole(Enum):
    NOT_STATED = "Use links and tax filing information"
    OUTSIDE = "Outside the parental family"
    MEMBER = "Family member without responsibility for care"
    RESPONSIBLE = "Parent or responsible guardian"


# An adult at home counts as another adult's child only from this distance in age.
# Below it a couple is far more common than a parent with a grown child.
GROWN_CHILD_AGE_GAP = 16

FAMILY_REFERENCE = "https://www.sos.ms.gov/adminsearch/ACCode/00000340c.pdf"


class ms_ccpp_family_role(Variable):
    value_type = Enum
    possible_values = MSCCPPFamilyRole
    default_value = MSCCPPFamilyRole.NOT_STATED
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.MS
    label = "Reported Mississippi CCPP family role"
    documentation = (
        "Use OUTSIDE for an independent relative and RESPONSIBLE for a guardian "
        "or a parent missing from the child's links. MEMBER includes income and "
        "family size without assigning responsibility. A count alone cannot "
        "distinguish an unnamed parent from a relative with another child."
    )
    reference = FAMILY_REFERENCE


def family_roles(person, period):
    # Part 17, definitions 43 and 63 and Rules 5.4 and 5.10.
    year = period.this_year
    person = OwnEntries(person, year, period.start)
    child = person("ms_ccpp_eligible_child", period)
    filer = person("is_tax_unit_head_or_spouse", year)
    first, second = co_resident_parent_indices(person, year)
    blank1 = person("parent_1_id", year) == 0
    blank2 = person("parent_2_id", year) == 0
    named = linked_child_count(person, year, child) > 0
    grandparent = filer & (
        linked_child_count(person, year, named & person("is_adult", year)) > 0
    )
    unit = person.tax_unit.reference_entity.members_entity_id
    parent_files = ((first >= 0) & (unit[first] == unit) & filer[first]) | (
        (second >= 0) & (unit[second] == unit) & filer[second]
    )
    no_resident = (first < 0) & (second < 0)
    # Spouses can file separately. Only a unit of two shows a couple.
    unit_id = person.spm_unit.reference_entity.members_entity_id
    marital_unit = person.marital_unit
    couple = (marital_unit.nb_persons() == 2) & (
        marital_unit.min(unit_id) == marital_unit.max(unit_id)
    )
    spouse = marital_unit.any(named) & (couple | person.tax_unit.any(child))
    # Preserve the claimant proxy when responsibility is unresolved. A spare
    # count is compatible with a missing link but could concern another child.
    unlinked = possible_parent(person, year)
    open_slot = blank1 | blank2
    claimant = (
        filer
        & ~child
        & (
            person.tax_unit.any(child & (no_resident | parent_files))
            | (unlinked & person.tax_unit.any(child & open_slot))
        )
    )
    presumed = ~child & unlinked & person.tax_unit.any(child & blank1 & blank2)
    married = filer & ~child & couple & marital_unit.any(claimant & ~grandparent)

    # A disabled claimant may herself qualify for care. Her reported child
    # can be on the other parent's return, but needs an open parent slot.
    spare = person("own_children_in_household", year) - linked_child_count(person, year)
    age = person("age", year)
    applicant = person.filled_array(False)
    others = person.filled_array(0)
    index = np.arange(person.count)
    for row in group_member_indices(person.household):
        possible = (row >= 0) & open_slot[row] & (age - age[row] >= PARENT_AGE_GAP)
        possible &= (first[row] != index) & (second[row] != index)
        possible &= (age[row] < 18) | (age - age[row] >= GROWN_CHILD_AGE_GAP)
        in_care = child[row] & (unit_id[row] == unit_id)
        applicant |= possible & in_care
        others = others + (possible & ~in_care)
    parent_claimant = child & filer & applicant & (spare > 0)
    # A filer who reports more children than the others can be is the parent
    # of a child in care, whoever claims that child.
    counted = filer & ~child & applicant & (spare > others)

    role = person("ms_ccpp_family_role", year)
    roles = role.possible_values
    return select(
        [
            role != roles.NOT_STATED,
            named | (filer & spouse & ~child),
            grandparent & ~child,
            claimant | presumed | married | parent_claimant | counted,
        ],
        [
            np.asarray(role, dtype=int),
            roles.RESPONSIBLE.index,
            roles.OUTSIDE.index,
            roles.RESPONSIBLE.index,
        ],
        default=roles.NOT_STATED.index,
    )


class ms_ccpp_resolved_family_role(Variable):
    value_type = Enum
    possible_values = MSCCPPFamilyRole
    default_value = MSCCPPFamilyRole.NOT_STATED
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.MS
    label = "Mississippi CCPP family role from reported relationships"
    reference = FAMILY_REFERENCE

    def formula_2021_01_01(person, period, parameters):
        # Rule 5.5 first applies in November 2021.
        return family_roles(person, max(period.first_month, to_period("2021-11")))


def current_roles(person, period):
    # Child eligibility normally depends only on annual inputs. Revisit it
    # for monthly overrides or a child count starting partway through a year.
    year = period.this_year
    if period.start < to_period("2021-11").start:
        return person.filled_array(MSCCPPFamilyRole.NOT_STATED.index)
    simulation = person.simulation
    for name in ("own_children_in_household", "ms_ccpp_eligible_child"):
        holder = simulation.get_holder(name)
        if any(
            year.start <= entry.start <= year.stop
            and (name == "ms_ccpp_eligible_child" or entry.start > year.start)
            for entry in holder.get_input_periods(simulation.branch_name)
        ):
            return family_roles(person, period)
    return person("ms_ccpp_resolved_family_role", year)


def family_member(person, period):
    return current_roles(person, period) != MSCCPPFamilyRole.OUTSIDE.index


def family_size(spm_unit, period):
    size = spm_unit("spm_unit_size", period.this_year)
    return max_(
        size - spm_unit.sum(~family_member(spm_unit.members, period)), 1
    ).astype(int)


class ms_ccpp_countable_military_retirement_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Mississippi CCPP countable military retirement income"
    defined_for = StateCode.MS
    reference = (
        # Rule 5.5, PDF pages 24-25
        "https://www.mdhs.ms.gov/wp-content/uploads/2023/09/deccd-child-policy-manual-2021-1.pdf#page=24",
        # Rule 5.4, PDF pages 28-29
        "https://www.sos.ms.gov/adminsearch/ACCode/00000340c.pdf#page=28",
    )

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve annual cents through monthly proration.
        self.dtype = np.dtype(np.float64)

    def formula(person, period, parameters):
        responsible = (
            current_roles(person, period) == MSCCPPFamilyRole.RESPONSIBLE.index
        )
        income = sum_monthly_income(person, period, ["military_retirement_income"])
        return where(responsible, income, 0)
