from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import is_adult
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


class mn_mfip_family_is_parents_and_children(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Minnesota family holds only minor children and their parents"
    documentation = (
        "An MFIP unit holds the minor children, their parents and the parents' "
        "spouses. One adult or one married couple counts as the parents, unless "
        "entries show that they are relatives: every minor child has a parent id "
        "and none names an adult in the family, or a member is entered as a "
        "grandparent raising a grandchild. A relative can choose to stay out of the "
        "unit, and no entry says what they chose. Two other adults count only if "
        "the parent ids of a minor child name both. A minor parent who lives with "
        "an adult is in a unit of their own."
    )
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.2",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.4",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = is_adult(spm_unit, period, parameters)
        adults = person.spm_unit.sum(adult)
        one_couple = spm_unit.all(~adult | (person.marital_unit.sum(adult) == adults))
        parent_1, parent_2 = co_resident_parent_indices(person, period)
        child_of_both = ~adult & (parent_1 >= 0) & (parent_2 >= 0)
        both_parents = spm_unit.any(child_of_both & (adults == 2))
        minor_parent = ~adult & person("is_parent", period) & (adults > 0)

        ids_for_all = spm_unit.any(~adult) & spm_unit.all(
            adult | has_parent_ids(person, period)
        )
        named_adult = adult & (linked_child_count(person, period, ~adult) > 0)
        only_other_adults = spm_unit.any(adult) & ~spm_unit.any(named_adult)
        relatives = (ids_for_all & only_other_adults) | spm_unit.any(
            person("is_grandparent_raising_grandchild", period)
        )
        return (one_couple | both_parents) & ~spm_unit.any(minor_parent) & ~relatives
