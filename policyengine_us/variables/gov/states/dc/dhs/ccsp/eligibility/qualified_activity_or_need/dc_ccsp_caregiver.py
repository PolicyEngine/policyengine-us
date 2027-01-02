from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)

# Even somebody only ten years younger may be a person's own child.
POSSIBLE_CHILD_AGE_GAP = 10


class dc_ccsp_caregiver(Variable):
    value_type = bool
    entity = Person
    label = "Caregiver for DC Child Care Subsidy Program activity and job search"
    definition_period = MONTH
    defined_for = StateCode.DC
    documentation = (
        "Use the co-resident parents in the same SPM unit whom the entries of "
        "the eligible children in care name, or of all eligible children if "
        "none has days of care. Include a named parent's spouse, also with a "
        "tax return of their own. Subtract children already linked to each "
        "adult from own_children_in_household. A residual count can identify "
        "a caregiver even beside two named parents if nobody outside care "
        "at least 10 years younger can explain it. With an open slot, also "
        "consider counts covering everyone at least 15 years younger. "
        "These age gaps are assumptions. Enter parent IDs to clarify them. "
        "Apply activity and parent waivers separately when the children can "
        "be matched to caregivers. Otherwise keep the family together. "
        "Include dependents who meet the count test even without parent IDs. "
        "Also use tax heads and spouses when no parent is found in the child's "
        "household and SPM unit, even if a parent ID was entered. So without a "
        "parent ID a grandparent who heads the return is taken for the "
        "caregiver, and the grandparent's DC unemployment benefits count. "
        "Supply caregiver status directly for other arrangements such as "
        "guardianship."
    )
    # PDF pages 8-10, 14, 28
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=8"

    def formula(person, period, parameters):
        proxy = person("is_tax_unit_head_or_spouse", period)
        # The child's age limits have no value before the first modeled year.
        if period.start.year < FIRST_MODELED_YEAR:
            return proxy

        # Only the parents of a child who attends care decide.
        child = children_in_care(person, period)
        unit = person.spm_unit.reference_entity.members_entity_id
        linked = np.zeros(person.count, dtype=bool)
        found = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, period):
            matches = child & (parent >= 0) & (unit[parent] == unit)
            found |= matches
            linked[parent[matches]] = True

        use_proxy = ~person.spm_unit.any(child) | person.spm_unit.any(child & ~found)
        spouse = _spouse_of(person, period, linked)
        by_count = _parent_by_count(person, period, child) & ~child
        return linked | by_count | (spouse & ~child) | (use_proxy & proxy)


def _spouse_of(person, period, selected):
    # Match spouses on joint or separate returns within the child's home and unit.
    filer = person("is_tax_unit_head_or_spouse", period)
    home = person.household.reference_entity.members_entity_id
    unit = person.spm_unit.reference_entity.members_entity_id
    couple = person.marital_unit
    partner = selected & filer
    return filer & (
        person.tax_unit.any(partner)
        | (
            (couple.nb_persons() == 2)
            & (couple.max(where(partner, unit, -1)) == unit)
            & (couple.max(where(partner, home, -1)) == home)
        )
    )


def sibling_caregivers(person, period, caregiver):
    """Two caregivers can name the same parent in either slot, even off-site."""
    year = period.this_year
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    unit = person.spm_unit.reference_entity.members_entity_id
    index = np.arange(person.count)
    siblings = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        other = (
            (member >= 0)
            & (member != index)
            & caregiver[member]
            & (unit[member] == unit)
        )
        siblings |= other & (
            ((first != 0) & ((first == first[member]) | (first == second[member])))
            | ((second != 0) & ((second == first[member]) | (second == second[member])))
        )
    return person.spm_unit.any(caregiver & siblings)


def shared_only_child(person, period, caregiver):
    # A grandparent's count may refer to the adult parent. Only combine
    # adults already identified as caregivers, including dependent parents.
    year = period.this_year
    child = person("is_child", year)
    open_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    named = linked_child_count(person, period, child) > 0
    age = person("age", year)
    youngest_adult = person.household.min(where(child, np.inf, age))
    # The count input requires an explicit link to any own child less
    # than 15 years younger. A linked adult already uses up this count.
    counted = (
        (person("own_children_in_household", year) == 1)
        & (age - youngest_adult < PARENT_AGE_GAP)
        & (linked_child_count(person, period, ~child) == 0)
    )
    parent = caregiver & ~child & (named | counted)
    return (
        (person.household.sum(child) == 1)
        & (person.spm_unit.sum(caregiver) == 2)
        & (person.spm_unit.sum(parent) == 2)
        & person.spm_unit.any(child & open_slot)
    )


def _parent_by_count(person, period, child):
    # own_children_in_household also counts grown children, such as the mother
    # who lives with a grandparent. So the count shows a parent of the children
    # only if it covers everybody in the home who is young enough, or if nobody
    # outside care can explain it, as for the father of one of two children in care.
    year = period.this_year
    own_children = person("own_children_in_household", year)
    if not (own_children > 0).any():
        return np.zeros(person.count, dtype=bool)
    remaining = own_children - linked_child_count(person, period)
    first, second = co_resident_parent_indices(person, period)
    open_child = child & ((first < 0) | (second < 0))
    age = person("age", year)
    index = np.arange(person.count)
    unit = person.spm_unit.reference_entity.members_entity_id
    outside_care = np.zeros(person.count)
    possible_children = np.zeros(person.count)
    has_open_child = person.spm_unit.any(open_child)
    younger = np.zeros(person.count)
    for member in household_member_indices(person):
        gap = where(member >= 0, age - age[member], 0)
        younger += gap >= PARENT_AGE_GAP
        named = (first[member] == index) | (second[member] == index)
        in_care = child[member] & (unit[member] == unit)
        outside_care += (gap >= PARENT_AGE_GAP) & ~named & ~in_care
        possible_children += (gap >= POSSIBLE_CHILD_AGE_GAP) & ~named & ~in_care
    covers_everybody = (own_children >= younger) & (remaining > outside_care)
    return person.spm_unit.any(child) & (
        (covers_everybody & has_open_child) | (remaining > possible_children)
    )


def children_in_care(person, period):
    child = person("dc_ccsp_eligible_child", period)
    attending = child & (
        person("childcare_attending_days_per_month", period.this_year) > 0
    )
    return where(person.spm_unit.any(attending), attending, child)


def child_rule(person, period, unit_name, child_name):
    # A supplied unit decision applies to the whole family.
    simulation = person.simulation
    if period in simulation.get_holder(unit_name).get_input_periods(
        simulation.branch_name
    ):
        return person.spm_unit(unit_name, period)
    return person(child_name, period)


def caregiver_matches(person, period, condition):
    """Return children with settled relationships and those with a matching adult."""
    child = children_in_care(person, period)
    unit = person.spm_unit.reference_entity.members_entity_id
    caregiver = person("dc_ccsp_caregiver", period)
    first, second = co_resident_parent_indices(person, period)
    matching = caregiver & condition
    with_spouse = matching | _spouse_of(person, period, matching)
    found = np.zeros(person.count, dtype=bool)
    result = np.zeros(person.count, dtype=bool)
    assigned = np.zeros(person.count, dtype=bool)
    for parent in (first, second):
        named = child & (parent >= 0) & (unit[parent] == unit) & caregiver[parent]
        found |= named
        result |= named & with_spouse[parent]
        assigned[parent[named]] = True
    assigned |= _spouse_of(person, period, assigned)

    # Count only remaining candidates. Never choose between two children.
    counted = _parent_by_count(person, period, child) & caregiver & ~child
    ambiguous = np.zeros(person.count, dtype=bool)
    if counted.any():
        index = np.arange(person.count)
        candidate = np.full(person.count, -1, dtype=int)
        for member in household_member_indices(person):
            possible = (
                counted
                & (member >= 0)
                & child[member]
                & (unit[member] == unit)
                & (first[member] != index)
                & (second[member] != index)
            )
            ambiguous |= possible & (candidate >= 0)
            candidate = where(possible, member, candidate)
        unique = (candidate >= 0) & ~ambiguous
        found[candidate[unique]] = True
        result[candidate[unique & matching]] = True
        assigned |= unique
    unresolved = (child & ~found) | (caregiver & ~assigned) | ambiguous
    return person.spm_unit.any(child) & ~person.spm_unit.any(unresolved), result
