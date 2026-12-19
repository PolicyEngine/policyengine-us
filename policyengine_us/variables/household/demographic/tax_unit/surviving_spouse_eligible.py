from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    tax_unit_parent_indices,
)


class surviving_spouse_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Qualifies for surviving spouse filing status"
    documentation = (
        "IRC 2(a)(1)(B) requires a dependent son, stepson, daughter or "
        "stepdaughter. For a confirmed child, the qualifying relative gross "
        "income test in IRC 152(d)(1)(B) is waived. A supplied relationship "
        "takes precedence over parent links and relationship flags. A parent "
        "link naming the filer also confirms a child relationship. When the "
        "relationship remains unknown, the ordinary dependency test applies. "
        "The dependent must share the filer's modeled household, and the "
        "filer must not have remarried. A child filing jointly in another "
        "tax unit can qualify through surviving_spouse_joint_return_child_id."
    )
    reference = (
        "https://www.irs.gov/irb/2017-07_IRB",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=15",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        is_head = person("is_tax_unit_head", period)
        is_surviving_spouse = person("is_surviving_spouse", period)
        surviving_spouse_head = tax_unit.any(is_head & is_surviving_spouse)
        is_dependent = person("is_tax_unit_dependent", period)

        # IRC 2(a)(1)(B)(i) limits the dependent to a son, stepson, daughter
        # or stepdaughter of the filer. Each person's parents, as rows: both
        # id slots resolved among household members and among tax unit
        # members, -1 when unresolved.
        rows = np.arange(person.count)
        parent_rows = [
            *co_resident_parent_indices(person, period),
            *tax_unit_parent_indices(person, period),
        ]
        parent_ids = [person("parent_1_id", period), person("parent_2_id", period)]

        def parents_of(of):
            safe = np.maximum(of, 0)
            return [where(of >= 0, parent[safe], -1) for parent in parent_rows]

        def ids_of(of):
            safe = np.maximum(of, 0)
            return [where(of >= 0, ids[safe], 0) for ids in parent_ids]

        def shares_id(ids, other_ids):
            shared = np.zeros(person.count, dtype=bool)
            for a in ids:
                for b in other_ids:
                    shared |= (a != 0) & (a == b)
            return shared

        # Row of the head of each person's tax unit.
        unit = person.tax_unit.reference_entity.members_entity_id
        head_by_unit = np.full(tax_unit.count, -1)
        head_by_unit[unit[is_head]] = rows[is_head]
        head = head_by_unit[unit]
        head_parents = parents_of(head)
        head_ids = ids_of(head)

        names_head = np.zeros(person.count, dtype=bool)
        is_head_grandchild = np.zeros(person.count, dtype=bool)
        is_head_niece_or_nephew = np.zeros(person.count, dtype=bool)
        for parent in parent_rows:
            names_head |= (head >= 0) & (parent == head)
            for grandparent in parents_of(parent):
                is_head_grandchild |= (head >= 0) & (grandparent == head)
            is_head_niece_or_nephew |= (parent >= 0) & shares_id(
                ids_of(parent), head_ids
            )
        is_head_ancestor = np.zeros(person.count, dtype=bool)
        for parent in head_parents:
            is_head_ancestor |= parent == rows
            for grandparent in parents_of(parent):
                is_head_ancestor |= grandparent == rows
        is_head_sibling = shares_id(parent_ids, head_ids)

        not_child = (
            is_head_ancestor
            | is_head_sibling
            | is_head_grandchild
            | is_head_niece_or_nephew
            | person("is_parent_of_filer_or_spouse", period)
            | person("is_grandparent_of_filer_or_spouse", period)
            | ~person("is_related_to_head_or_spouse", period)
        )
        relationship = person("surviving_spouse_dependent_relationship", period)
        relationships = relationship.possible_values
        confirmed_child = (relationship == relationships.CHILD) | names_head
        legacy_child = ~not_child & person("is_child_dependent", period)
        is_child = (relationship != relationships.OTHER) & (
            confirmed_child | legacy_child
        )

        household = person.household.reference_entity.members_entity_id
        shares_home = (head >= 0) & (household == household[np.maximum(head, 0)])
        has_qualifying_child = tax_unit.any(is_dependent & is_child & shares_home)
        has_qualifying_child |= _has_qualifying_joint_return_child(
            tax_unit, period, is_head & is_surviving_spouse, unit
        )

        # A married couple can head two separate tax units.
        in_couple = person.marital_unit.nb_persons() == 2
        remarried = tax_unit("tax_unit_married", period) | tax_unit.any(
            is_head & in_couple
        )
        return surviving_spouse_head & has_qualifying_child & ~remarried


def _has_qualifying_joint_return_child(tax_unit, period, is_widowed_head, units):
    child_id = tax_unit("surviving_spouse_joint_return_child_id", period)
    if not np.any(child_id):
        return child_id != 0

    person = tax_unit.members
    child_id = tax_unit.project(child_id)
    person_id = person("person_id", period)
    joint_filer = person.tax_unit("tax_unit_married", period) & person(
        "is_tax_unit_head_or_spouse", period
    )
    matches = np.zeros(person.count, dtype=int)
    qualifies = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        names_member = (
            is_widowed_head
            & (child_id != 0)
            & (member >= 0)
            & (person_id[member] == child_id)
        )
        matches += names_member
        qualifies |= names_member & (units[member] != units) & joint_filer[member]
    return tax_unit.any(qualifies & (matches == 1))
