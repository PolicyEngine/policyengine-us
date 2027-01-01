from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_is_parent import (
    OwnEntries,
    parent_rows,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    is_parent_of_any,
    linked_child_count,
    possible_parent,
)


class ILCCAPFamilyRole(Enum):
    NOT_STATED = "No family role reported"
    OUTSIDE = "Outside the applicant's family"
    MEMBER = "Family member without responsibility for care"
    RESPONSIBLE = "Parent or guardian responsible for care"


class il_ccap_family_role(Variable):
    value_type = Enum
    possible_values = ILCCAPFamilyRole
    default_value = ILCCAPFamilyRole.NOT_STATED
    entity = Person
    definition_period = YEAR
    label = "Reported Illinois CCAP family role"
    defined_for = StateCode.IL
    documentation = "IDHS 01.01.02, example 9. Report independent relatives as outside."


class il_ccap_resolved_family_role(Variable):
    value_type = Enum
    possible_values = ILCCAPFamilyRole
    default_value = ILCCAPFamilyRole.NOT_STATED
    entity = Person
    definition_period = YEAR
    label = "Illinois CCAP family role after resolving parent links"
    defined_for = StateCode.IL

    def formula_2026(person, period, parameters):
        person = OwnEntries(person, period, period.start)
        # OwnEntries has already resolved both slots if any IDs carried over.
        if "co_resident_parent_1_index" not in person.values:
            first, second = parent_rows(person, period)
            person.values["co_resident_parent_1_index"] = first
            person.values["co_resident_parent_2_index"] = second
        limit = parameters(period).gov.states.il.dhs.ccap.age_limit.own_child
        return _resolve_family(person, period.first_month, limit)


def _resolve_family(person, period, own_child_limit=None):
    eligible_child = person("il_ccap_eligible_child", period)
    head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
    first, second = co_resident_parent_indices(person, period)
    no_resident_parent = (first < 0) & (second < 0)
    # A named parent filing on the child's return also brings in
    # their spouse. A dependent parent does not bring in the filers.
    unit = person.tax_unit.reference_entity.members_entity_id
    parent_files = ((first >= 0) & (unit[first] == unit) & head_or_spouse[first]) | (
        (second >= 0) & (unit[second] == unit) & head_or_spouse[second]
    )
    # A spare child count preserves the claimant fallback when a slot is
    # blank. It cannot establish which child the claimant is raising.
    year = period.this_year
    other_slot_blank = ((first >= 0) & (person("parent_2_id", year) == 0)) | (
        (second >= 0) & (person("parent_1_id", year) == 0)
    )
    other_parent = possible_parent(person, year) & person.tax_unit.any(
        eligible_child & other_slot_blank
    )
    named = linked_child_count(person, year, eligible_child) > 0
    spouse = person.marital_unit.any(named)
    spouse_of_parent = spouse & person.tax_unit.any(eligible_child)
    responsible = (
        head_or_spouse
        & ~eligible_child
        & (
            person.tax_unit.any(eligible_child & (no_resident_parent | parent_files))
            | other_parent
            | spouse_of_parent
        )
    )
    parent = is_parent_of_any(person, period.this_year, eligible_child)
    if year.start.year < 2026:
        return responsible | parent

    # own_children_in_household also counts grown children, such as a filer who
    # claims a grandparent. A claimed person's count shows a parent of a child in
    # care only if the others in the home can't explain it.
    age = person("age", year)
    others = np.zeros(person.count)
    for member in group_member_indices(person.household):
        gap = where(member >= 0, age - age[member], 0)
        others += (gap >= PARENT_AGE_GAP) & ~eligible_child[member]
    parent &= (
        head_or_spouse | named | (person("own_children_in_household", year) > others)
    )

    role = person("il_ccap_family_role", year)
    roles = role.possible_values
    # IDHS 01.01.02, example 9 excludes unsupported grandparents.
    supported = person("is_tax_unit_dependent", year) & person.tax_unit.any(
        head_or_spouse & (named | spouse)
    )
    grandparent = (linked_child_count(person, year, named) > 0) & ~supported
    # Both distinct slots must be filled on every child. An explicit
    # nonresident ID fills a slot, but a missing or duplicate ID does not.
    one = person("parent_1_id", year)
    two = person("parent_2_id", year)
    complete = (one != 0) & (two != 0) & (one != two) & ~no_resident_parent
    # A slot that matches multiple residents is unresolved, not evidence
    # that the other parent lives elsewhere.
    ids = person("person_id", year)
    if np.any(complete & ((first < 0) | (second < 0))):
        for member in group_member_indices(person.household):
            ambiguous = ((first < 0) & (one == ids[member])) | (
                (second < 0) & (two == ids[member])
            )
            complete &= ~((member >= 0) & ambiguous)
    children = eligible_child | (
        person("is_child", year) & person("is_tax_unit_dependent", year)
    )
    separate = (
        head_or_spouse
        & (ids != 0)
        & ~person.tax_unit.any(children | named)
        & person.spm_unit.any(eligible_child)
        & ~person.spm_unit.any(children & ~complete)
    )
    # IDHS 01.01.02 includes both the applicant's children and
    # their other resident parents, even on separate returns.
    family_parent = named | spouse
    # A parent's own child count also shows a child without parent IDs, if it
    # covers everybody in the home who has none and is young enough.
    unnamed = person("own_children_in_household", year) - linked_child_count(
        person, year
    )
    counting = family_parent & (unnamed > 0)
    parent_age = person.household.max(where(counting, age, -1))
    possible = (
        ~family_parent
        & ~has_parent_ids(person, year)
        & (parent_age - age >= PARENT_AGE_GAP)
    )
    counted = possible & (
        person.household.sum(possible)
        <= person.household.max(where(counting, unnamed, 0))
    )
    own_child = (age < own_child_limit) & (
        ((first >= 0) & family_parent[first])
        | ((second >= 0) & family_parent[second])
        | counted
    )
    sibling_parent = linked_child_count(person, year, own_child) > 0
    # IDHS 01.01.02, example 4 leaves out the applicant's brothers and sisters,
    # whom an independent grandparent supports.
    outside_parent = grandparent & ~named & ~spouse
    applicant_sibling = (
        person("is_tax_unit_dependent", year)
        & ~eligible_child
        & ~own_child
        & person.tax_unit.any(head_or_spouse & outside_parent)
        & (
            ((first >= 0) & outside_parent[first])
            | ((second >= 0) & outside_parent[second])
            | ~person.tax_unit.any(named | spouse)
        )
    )
    # Keep the original filer activity test for an unresolved claimant.
    return select(
        [
            role == roles.OUTSIDE,
            role == roles.MEMBER,
            role == roles.RESPONSIBLE,
            spouse | named,
            grandparent | applicant_sibling,
            separate & own_child,
            separate & ~sibling_parent,
            responsible | parent,
            ~head_or_spouse,
        ],
        [
            roles.OUTSIDE,
            roles.MEMBER,
            roles.RESPONSIBLE,
            roles.RESPONSIBLE,
            roles.OUTSIDE,
            roles.MEMBER,
            roles.OUTSIDE,
            roles.RESPONSIBLE,
            roles.MEMBER,
        ],
        default=roles.NOT_STATED,
    )


def family_size(spm_unit, period):
    year = period.this_year
    role = spm_unit.members("il_ccap_resolved_family_role", year)
    outside = role == role.possible_values.OUTSIDE
    return where(
        spm_unit.any(outside), spm_unit.sum(~outside), spm_unit("spm_unit_size", year)
    )


def working_parents(person, period):
    year = period.this_year
    role = person("il_ccap_resolved_family_role", year)
    return (role == role.possible_values.RESPONSIBLE) | (
        (role == role.possible_values.NOT_STATED)
        & person("is_tax_unit_head_or_spouse", year)
    )


class il_ccap_countable_military_retirement_pay(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Illinois CCAP countable military retired pay"
    defined_for = StateCode.IL
    reference = (
        # IDHS CCAP Policies 01.02.02(5) and 01.02.03(27).
        "https://www.dhs.state.il.us/page.aspx?item=10163",
        "https://www.dhs.state.il.us/page.aspx?item=10160",
    )

    def formula(person, period, parameters):
        if period.start.year < 2026:
            responsible = _resolve_family(person, period)
        else:
            role = person("il_ccap_resolved_family_role", period.this_year)
            responsible = role == role.possible_values.RESPONSIBLE
        pay = person("military_retirement_pay", period)
        return where(responsible, pay, 0)
