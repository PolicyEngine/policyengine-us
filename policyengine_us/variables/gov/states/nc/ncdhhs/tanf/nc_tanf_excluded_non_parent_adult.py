from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    is_parent_of_child_in_spm_unit,
)


class nc_tanf_excluded_non_parent_adult(Variable):
    value_type = bool
    entity = Person
    label = "Identified non-parent adult excluded from North Carolina Work First"
    documentation = (
        "Such an adult isn't in the payment, and neither their income nor their "
        "savings count. The entries show it if is_grandparent_raising_grandchild "
        "marks the adult or their spouse, or if the parent ids rule the adult "
        "out for every child in the unit. They do so for a child with both ids "
        "entered, and for a child who shares a parent with the adult or whose "
        "named parent is the adult's child, brother or sister. One blank id can "
        "otherwise hide an unmarried parent, whose income counts, so the result "
        "is then false."
    )
    definition_period = MONTH
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf115.pdf#page=1",
    )

    def formula_2017_02_01(person, period, parameters):
        caretaker = person("nc_tanf_non_parent_caretaker", period)
        child = person("nc_tanf_qualifying_child", period)
        parent = is_parent_of_child_in_spm_unit(person, period.this_year, child)
        parent_or_spouse = person.marital_unit.any(parent)
        marked = person.marital_unit.any(
            person("is_grandparent_raising_grandchild", period)
        )
        ruled_out = person.spm_unit.any(child) & ~may_be_unnamed_parent(
            person, period.this_year, child
        )
        qualified = person("nc_tanf_immigration_status_eligible", period)
        return caretaker | (
            ~child & ~qualified & ~parent_or_spouse & (marked | ruled_out)
        )


def may_be_unnamed_parent(person, period, child):
    """Whether a blank parent id of a child in the unit can stand for a person."""
    id_1 = person("parent_1_id", period)
    id_2 = person("parent_2_id", period)
    first, second = co_resident_parent_indices(person, period)
    own_index = np.arange(person.count)
    blank_id = child & ((id_1 == 0) | (id_2 == 0) | (id_1 == id_2))

    def shares_parent(other):
        return ((id_1 != 0) & ((id_1 == id_1[other]) | (id_1 == id_2[other]))) | (
            (id_2 != 0) & ((id_2 == id_1[other]) | (id_2 == id_2[other]))
        )

    possible = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        relative = shares_parent(member)
        for named in (first[member], second[member]):
            parent_of_named = (first[named] == own_index) | (second[named] == own_index)
            relative = relative | (
                (named >= 0) & (parent_of_named | shares_parent(named))
            )
        possible |= (member >= 0) & blank_id[member] & ~relative
    return possible
