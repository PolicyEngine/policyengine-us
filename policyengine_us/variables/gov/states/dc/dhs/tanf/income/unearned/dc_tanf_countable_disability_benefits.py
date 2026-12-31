from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    CHILD_AGE_LIMIT,
    PARENT_AGE_GAP,
    dc_tanf_parent_entries,
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
)


def lives_with(person, group, people):
    """Whether one of these people is in each person's home and in their group.

    A tax return can hold somebody who lives elsewhere, such as a child who is
    claimed by the other parent.
    """
    homes = person.spm_unit.reference_entity.members_entity_id
    found = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(group):
        found |= (member >= 0) & (homes[member] == homes) & people[member]
    return found


def ids_name(person, period, children):
    """Whether the parent ids of one of these children at home name each person."""
    first, second = co_resident_parent_indices(person, period)
    rows = np.arange(person.count)
    named = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        by_child = (first[member] == rows) | (second[member] == rows)
        named |= (member >= 0) & children[member] & by_child
    return named


def ids_show_one_unit(person, period, children):
    """Whether parent ids show that all these children at home belong to one unit.

    A child who shares a parent with each of the others and names every parent at
    home ties them together. A child on SSI isn't in the unit, and the others may be
    two families without them. So the ids show one unit if a child without SSI ties
    everybody together, or if every child does.
    """
    year = period.this_year
    home = person.spm_unit
    ids = [person(name, year) for name in ("parent_1_id", "parent_2_id")]
    first, second = co_resident_parent_indices(person, period)
    parents = ids_name(person, period, children)
    siblings = np.zeros(person.count)
    named = np.zeros(person.count)
    for member in group_member_indices(home):
        here = member >= 0
        shared = [(a != 0) & (a == b[member]) for a in ids for b in ids]
        siblings += here & children[member] & np.any(shared, axis=0)
        named += here & parents[member] & ((first == member) | (second == member))
    count = home.sum(children)
    ties = children & (siblings == count) & (named == home.sum(parents))
    without_ssi = ~dc_tanf_receives_ssi(person, period)
    return home.any(ties & without_ssi) | (home.sum(ties) == count)


class dc_tanf_countable_disability_benefits(Variable):
    value_type = float
    entity = Person
    label = "Disability benefits counted by DC Temporary Assistance for Needy Families (TANF) and General Assistance for Children (GAC)"
    documentation = (
        "The part of disability_benefits that counts as unearned income. TANF "
        "counts it for the children, their parents, and a pregnant person "
        "without children at home, but not for anyone on SSI. It counts nothing "
        "if the home may hold two assistance units. The ids of both natural or "
        "adoptive parents of every child show who the parents are. Without them, "
        "own_children_in_household shows a parent if it covers everybody at home "
        "who is at least 15 years younger. With neither, an adult who claims the "
        "children is taken for a parent. Only an id shows a parent who is less than "
        "15 years older than one of the children. "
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
        old_enough, parent, _, _ = dc_tanf_parent_entries(person, period, related_child)
        filer = person("is_tax_unit_head_or_spouse", period)
        claims = filer & lives_with(person, person.tax_unit, related_child)
        # A teenager can be the parent of a baby at home, too.
        possible_parent = old_enough & ~claims

        # Without entries, an adult who claims the children is taken for a parent,
        # unless somebody else at home could be that adult's child and their parent.
        age = person("age", year)
        youngest_possible_parent = home.min(where(possible_parent, age, np.inf))
        may_be_grandparent = age - youngest_possible_parent >= PARENT_AGE_GAP
        counted_children = person("own_children_in_household", year) > 0
        linked = ids_name(person, period, related_child)
        entered = home.any(counted_children | linked)
        # A count can mean another child, so ids that name both parents of every
        # child come first. Without ids, somebody too close in age to one of the
        # children isn't taken for a parent.
        oldest_child = home.max(where(related_child, age, -np.inf))
        old_enough_for_all = age - oldest_child >= PARENT_AGE_GAP
        parent = linked | (parent & counted_children & old_enough_for_all)
        both_ids = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        all_named = ~home.any(related_child & ~both_ids)
        looks_like_parent = claims & old_enough_for_all & ~may_be_grandparent
        is_parent = home.any(related_child) & where(
            all_named, linked, where(entered, parent, looks_like_parent)
        )
        # A parent who is married to somebody without a child in common may choose
        # to stay out of the unit (4-205.15(a)(1)). Another relative can't join it
        # while a parent lives in the home (4-205.15(d)).
        other_filer = filer & ~is_parent
        may_stay_out = filer & lives_with(person, person.tax_unit, other_filer)
        other_adult = ~child & ~is_parent
        may_stay_out |= lives_with(person, person.marital_unit, other_adult)
        parent_in_unit = is_parent & ~may_stay_out

        # Children who share no parent are two units, unless a child in common or a
        # married parent who joins with the stepparent brings them together. Parent
        # ids show that first, then counts. Without entries, the children are taken
        # for one family only if they are all on one tax return, and everybody at home
        # who claims them is old enough.
        returns = person.tax_unit.reference_entity.members_entity_id
        first_return = home.min(where(related_child, returns, np.inf))
        looks_like_one = home.any(claims) & ~home.any(
            (related_child & (returns != first_return))
            | (claims & ~old_enough_for_all)
            | possible_parent
        )
        one_family = where(
            home.any(related_child & has_parent_ids(person, year)),
            ids_show_one_unit(person, period, related_child),
            where(home.any(counted_children), home.any(parent), looks_like_one),
        )
        several = home.sum(related_child) > 1
        # A minor with a tax return of their own isn't among the children here. By law
        # the minor can still be a child of somebody's unit, and the minor's own child
        # may be left out of it (ESA Policy Manual, PDF pages 97 and 104).
        minor_filer = home.any(filer & (age < CHILD_AGE_LIMIT)) & home.any(
            age >= CHILD_AGE_LIMIT
        )
        # A pregnant person beside another family is a unit of their own.
        pregnant = person("is_pregnant", year)
        two_units = (
            (several & ~one_family)
            | minor_filer
            | home.any(pregnant & ~child & ~is_parent)
        )
        # Without a child at home, the pregnant person alone is the unit.
        expecting = pregnant & (home.sum(pregnant) == 1)
        expecting &= ~home.any(related_child) & ~minor_filer
        # 4-205.15(e)(3) leaves out a noncitizen without an eligible status.
        adult = (parent_in_unit & ~two_units) | expecting
        adult &= person("dc_tanf_immigration_status_eligible_person", period)
        in_tanf_unit = (related_child & ~two_units) | adult
        # In General Assistance for Children only siblings share a unit.
        in_gac_unit = unrelated_child & (
            (home.sum(unrelated_child) == 1)
            | ids_show_one_unit(person, period, unrelated_child)
        )
        # An SSI recipient isn't in the unit (4-205.15(e)(1)).
        counts = (in_tanf_unit | in_gac_unit) & ~dc_tanf_receives_ssi(person, period)
        return benefits * counts
