from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
    dc_tanf_parent_entries,
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


def files_and_lives_with(person, people):
    """Whether one of these people is on each person's tax return and in their home.

    A tax return can hold somebody who lives elsewhere, such as a child who is
    claimed by the other parent.
    """
    homes = person.spm_unit.reference_entity.members_entity_id
    found = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.tax_unit):
        found |= (member >= 0) & (homes[member] == homes) & people[member]
    return found


def ids_show_siblings(person, year, children):
    """Whether one of these children shares a parent id with each of the others at home."""
    home = person.spm_unit
    ids = [person(name, year) for name in ("parent_1_id", "parent_2_id")]
    siblings = np.zeros(person.count)
    for member in group_member_indices(home):
        shared = [(a != 0) & (a == b[member]) for a in ids for b in ids]
        siblings += (member >= 0) & children[member] & np.any(shared, axis=0)
    return home.any(children & (siblings == home.sum(children)))


class dc_tanf_countable_disability_benefits(Variable):
    value_type = float
    entity = Person
    label = "Disability benefits counted by DC Temporary Assistance for Needy Families (TANF) and General Assistance for Children (GAC)"
    documentation = (
        "The part of disability_benefits that counts as unearned income. TANF "
        "counts it for the children, their parents, and a pregnant person "
        "without children at home, but not for anyone on SSI. It counts nothing "
        "if the home may hold two assistance units. Parent ids for every child "
        "show who the parents are. Without them, own_children_in_household shows a "
        "parent if it covers everybody at home who is at least 15 years younger. "
        "With neither, an adult who claims the children is taken for a parent. "
        "General Assistance for Children counts the child's own benefits if no "
        "other unrelated child lives in the home or parent ids show that they are "
        "siblings."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(4)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15",
        # Part IV, Sections 1.3 (Mandatory Group Members) and 1.10 (Groups With No
        # Children).
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=92",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=103",
        # Part VI, Section 4.10 (Disability Benefits).
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=261",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        # The model pays a home as one unit, whoever is in it by law. Benefits of
        # somebody outside the unit, or of one unit out of two, would come off
        # another family's payment. So they count only if the entries show one
        # unit with the person in it.
        benefits = person("disability_benefits", period)
        if not np.any(benefits):
            return benefits
        year = period.this_year
        home = person.spm_unit
        child = person("dc_pap_eligible_child", period)
        unrelated_child = dc_tanf_unrelated_child(person, period)
        related_child = child & ~unrelated_child
        old_enough, parent, _, one_family = dc_tanf_parent_entries(
            person, period, related_child
        )
        filer = person("is_tax_unit_head_or_spouse", period)
        claims = filer & files_and_lives_with(person, related_child)
        # A teenager can be the parent of a baby at home, too.
        possible_parent = old_enough & ~claims

        # Without entries, an adult who claims the children is taken for a parent,
        # unless somebody else at home could be that adult's child and their parent.
        age = person("age", year)
        youngest_possible_parent = home.min(where(possible_parent, age, np.inf))
        may_be_grandparent = age - youngest_possible_parent >= PARENT_AGE_GAP
        counted_children = person("own_children_in_household", year) > 0
        linked = linked_child_count(person, year, related_child) > 0
        entered = home.any(counted_children | linked)
        # A count can mean another child, so ids that name both parents of every
        # child come first.
        both_ids = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        all_named = ~home.any(related_child & ~both_ids)
        is_parent = home.any(related_child) & where(
            all_named, linked, where(entered, parent, claims & ~may_be_grandparent)
        )
        # A parent who is married to somebody without a child in common may choose
        # to stay out of the unit (4-205.15(a)(1)). Another relative can't join it
        # while a parent lives in the home (4-205.15(d)).
        with_other_filer = filer & files_and_lives_with(person, filer & ~is_parent)
        parent_in_unit = is_parent & ~with_other_filer

        # Children without a common parent are two units. A minor parent's child may
        # be left out of the unit (ESA Policy Manual, PDF page 97). And a pregnant
        # person beside another family is a unit of their own.
        returns = person.tax_unit.reference_entity.members_entity_id
        first_return = home.min(where(claims, returns, np.inf))
        two_returns = home.any(claims & (returns != first_return))
        one_family = where(
            all_named, ids_show_siblings(person, year, related_child), one_family
        )
        several = home.sum(related_child) > 1
        in_doubt = entered | home.any(
            possible_parent | (related_child & has_parent_ids(person, year))
        )
        pregnant = person("is_pregnant", year)
        two_units = (~one_family & (two_returns | (several & in_doubt))) | home.any(
            pregnant & ~child & ~is_parent
        )
        # Without a child at home, the pregnant person alone is the unit.
        expecting = pregnant & ~home.any(related_child) & (home.sum(pregnant) == 1)
        # 4-205.15(e)(3) leaves out a noncitizen without an eligible status.
        adult = (parent_in_unit & ~two_units) | expecting
        adult &= person("dc_tanf_immigration_status_eligible_person", period)
        in_tanf_unit = (related_child & ~two_units) | adult
        # In General Assistance for Children only siblings share a unit.
        in_gac_unit = unrelated_child & (
            (home.sum(unrelated_child) == 1)
            | ids_show_siblings(person, year, unrelated_child)
        )
        # An SSI recipient isn't in the unit (4-205.15(e)(1)).
        counts = (in_tanf_unit | in_gac_unit) & ~dc_tanf_receives_ssi(person, period)
        return benefits * counts
