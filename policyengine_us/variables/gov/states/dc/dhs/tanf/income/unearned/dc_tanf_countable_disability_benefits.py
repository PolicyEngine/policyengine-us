from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    CHILD_AGE_LIMIT,
    PARENT_AGE_GAP,
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
    dc_tanf_unrelated_dependent,
)
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    entered_for,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
)


def count_at_home(person, group, people):
    """How many of these people are in each person's home and in their group.

    A tax return can hold somebody who lives elsewhere, such as a child who is
    claimed by the other parent.
    """
    homes = person.spm_unit.reference_entity.members_entity_id
    count = np.zeros(person.count)
    for member in group_member_indices(group):
        count += (member >= 0) & (homes[member] == homes) & people[member]
    return count


def outside_every_unit(person, period, parameters):
    """Whether somebody is on SSI, or a teenager who has left school.

    Neither one can be in a unit (4-205.15(c) and (e)(1)), but a child like that can
    still give the parents one (ESA Policy Manual, PDF page 103).
    """
    p = parameters(period).gov.states.dc.dhs.tanf.age_threshold
    year = period.this_year
    child = person("dc_pap_eligible_child", period)
    # At these ages is_in_k12_school is true without an entry. An entry for one
    # person fills in false for everybody else.
    attends = (
        person("is_in_k12_school", year)
        | ~entered_for(person, "is_in_k12_school", year)
        | person("is_in_secondary_school", year)
        | (person("dc_pap_full_time_secondary_student", period) == 1)
    )
    age = person("age_in_month", period)
    left_school = child & (age >= p.school_attendance) & ~attends
    return dc_tanf_receives_ssi(person, period) | left_school


def answers_no(person, period):
    """Whose own entries say that they aren't the parent of all these children.

    Parent ids name stepparents too. So a count of fewer children than name somebody
    shows a stepparent. An entry for one person fills in false or 0 for everybody
    else, so only a person's own entry is an answer.
    """
    year = period.this_year
    count = person("own_children_in_household", year)
    too_few = (count == 0) | (count < linked_child_count(person, year))
    return (
        person("is_grandparent_raising_grandchild", year)
        | (entered_for(person, "is_parent", year) & ~person("is_parent", year))
        | (entered_for(person, "own_children_in_household", year) & too_few)
    )


def may_be_stepparent(person, period):
    """Spouses whom the same child names, if they have no count of own children."""
    year = period.this_year
    first, second = co_resident_parent_indices(person, period)
    both = (first >= 0) & (second >= 0)
    first, second = first[both], second[both]
    filer = person("is_tax_unit_head_or_spouse", year)
    returns = person.tax_unit.reference_entity.members_entity_id
    couples = person.marital_unit.reference_entity.members_entity_id
    joint = filer[first] & filer[second] & (returns[first] == returns[second])
    spouses = joint | (couples[first] == couples[second])
    named = np.zeros(person.count, dtype=bool)
    named[first[spouses]] = True
    named[second[spouses]] = True
    return named & ~entered_for(person, "own_children_in_household", year)


def ids_without(person, period, doubtful):
    """Both parent ids with the row of the parent at home, without these people."""
    links = []
    rows = co_resident_parent_indices(person, period)
    for name, row in zip(("parent_1_id", "parent_2_id"), rows):
        drop = (row >= 0) & doubtful[row]
        parent_id = person(name, period.this_year)
        links.append((where(drop, 0, parent_id), where(drop, -1, row)))
    return links


def ids_name(person, links, children):
    """Whether the parent ids of one of these children at home name each person."""
    rows = np.arange(person.count)
    named = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        by_child = np.any([row[member] == rows for _, row in links], axis=0)
        named |= (member >= 0) & children[member] & by_child
    return named


def ids_show_one_unit(person, links, children, outside):
    """Whether parent ids show that all these children at home belong to one unit.

    A child who shares a parent with each of the others and names every parent at
    home ties them together. Somebody outside every unit can't tie the others: they
    may be two families. So the ids show one unit if another child ties everybody
    together, or if every child does.
    """
    home = person.spm_unit
    ids = [parent_id for parent_id, _ in links]
    parents = ids_name(person, links, children)
    siblings = np.zeros(person.count)
    named = np.zeros(person.count)
    for member in group_member_indices(home):
        here = member >= 0
        shared = [(a != 0) & (a == b[member]) for a in ids for b in ids]
        siblings += here & children[member] & np.any(shared, axis=0)
        by_child = np.any([row == member for _, row in links], axis=0)
        named += here & parents[member] & by_child
    count = home.sum(children)
    ties = children & (siblings == count) & (named == home.sum(parents))
    return home.any(ties & ~outside) | (home.sum(ties) == count)


class dc_tanf_countable_disability_benefits(Variable):
    value_type = float
    entity = Person
    label = "Disability benefits counted by DC Temporary Assistance for Needy Families (TANF) and General Assistance for Children (GAC)"
    documentation = """
    The part of disability_benefits that counts as unearned income. The Program
    on Work, Employment, and Responsibility (POWER) follows TANF.

    TANF counts it for the children, their parents, and a pregnant person
    without children at home. It doesn't count it for anyone on SSI, for a child
    of 16 or 17 who has left school, or if the home may hold two assistance
    units.

    These entries show a parent:

    - A child's parent id that names somebody at home. If every child has both
      ids, only an id can show a parent.
    - own_children_in_household, if it covers everybody in the household who is
      at least 15 years younger, apart from unrelated dependents.
    - The tax return, if no id shows a parent and nobody at home has a count
      above 0. An adult who claims the children is taken for a parent, unless
      somebody else at home could be that adult's child and the children's
      parent.

    Only an id shows a parent who is less than 15 years older than one of the
    children.

    These entries rule a person out: 0 own children, fewer own children than the
    children who name the person, is_parent as false, and
    is_grandparent_raising_grandchild as true. An id can name a stepparent too.
    So spouses whom the same child names count as parents only if
    own_children_in_household is entered for them.

    General Assistance for Children counts the child's own benefits if no other
    unrelated child lives in the home or parent ids show that they are siblings.
    """
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(4)",
        # Section 2(j) has the same pensions, retirement benefits and annuities since
        # April 20, 1999.
        "https://code.dccouncil.gov/us/dc/council/laws/docs/12-241.pdf#page=5",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15",
        # POWER has TANF's factors, standards and methodology.
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(a)",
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
        # another family's payment. So they count only if the entries point to one
        # unit with the person in it.
        benefits = person("disability_benefits", period)
        if not np.any(benefits):
            return benefits
        year = period.this_year
        home = person.spm_unit
        child = person("dc_pap_eligible_child", period)
        unrelated_child = dc_tanf_unrelated_child(person, period)
        related_child = child & ~unrelated_child
        outside = outside_every_unit(person, period, parameters)
        # The model looks for the head of a return among adults. Without one, a minor
        # who isn't a dependent files it.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        files_alone = ~person("is_tax_unit_dependent", period) & ~(
            person.tax_unit.any(head_or_spouse)
        )
        filer = head_or_spouse | files_alone
        claims = filer & (count_at_home(person, person.tax_unit, related_child) > 0)
        # Somebody too close in age to a child isn't taken for a parent without an id.
        # A teenager can be the parent of a baby at home, too.
        age = person("age", year)
        youngest_child = home.min(where(related_child, age, np.inf))
        oldest_child = home.max(where(related_child, age, -np.inf))
        old_enough_for_all = age - oldest_child >= PARENT_AGE_GAP
        possible_parent = (age - youngest_child >= PARENT_AGE_GAP) & ~claims

        # own_children_in_household also counts grown children, and children in another
        # SPM unit of the household. So a count shows a parent only if it covers
        # everybody in the household who is young enough, apart from unrelated
        # dependents.
        younger = np.zeros(person.count)
        unrelated = dc_tanf_unrelated_dependent(person, period)
        for member in household_member_indices(person):
            far_younger = age - age[member] >= PARENT_AGE_GAP
            younger += (member >= 0) & ~unrelated[member] & far_younger
        own_children = person("own_children_in_household", year)
        covers_all = (own_children >= younger) & (
            own_children >= home.sum(related_child)
        )
        counted_children = own_children > 0
        no_parent = answers_no(person, period) | may_be_stepparent(person, period)
        links = ids_without(person, period, no_parent)
        linked = ids_name(person, links, related_child)
        shown_by_count = ~child & counted_children & covers_all & old_enough_for_all
        parent = (linked | shown_by_count) & ~no_parent
        entered = home.any(counted_children | linked)

        # Without entries, an adult who claims the children is taken for a parent,
        # unless somebody else at home could be that adult's child and their parent.
        youngest_possible_parent = home.min(where(possible_parent, age, np.inf))
        may_be_grandparent = age - youngest_possible_parent >= PARENT_AGE_GAP
        # A count can mean another child, so ids that name both parents of every
        # child come first.
        both_ids = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        all_named = ~home.any(related_child & ~both_ids)
        looks_like_parent = (
            claims & old_enough_for_all & ~may_be_grandparent & ~no_parent
        )
        is_parent = home.any(related_child) & where(
            all_named, linked, where(entered, parent, looks_like_parent)
        )
        # A parent who is married to somebody without a child in common may choose
        # to stay out of the unit (4-205.15(a)(1)), also if the spouse lives elsewhere.
        # Another relative can't join it while a parent lives in the home
        # (4-205.15(d)).
        tax_unit, couple = person.tax_unit, person.marital_unit
        parents_on_return = count_at_home(person, tax_unit, filer & is_parent)
        parents_in_couple = count_at_home(person, couple, ~child & is_parent)
        may_stay_out = (filer & (tax_unit.sum(filer) > parents_on_return)) | (
            couple.sum(~child) > parents_in_couple
        )
        parent_in_unit = is_parent & ~may_stay_out

        # Children who share no parent are two units, unless a child in common or a
        # married parent who joins with the stepparent brings them together. Parent
        # ids show that first, then counts. Without entries, the children are taken
        # for one family only if they are all on one tax return, and everybody at home
        # who claims them is old enough.
        returns = person.tax_unit.reference_entity.members_entity_id
        first_return = home.min(where(related_child, returns, np.inf))
        looks_like_one = home.any(claims & ~no_parent) & ~home.any(
            (related_child & (returns != first_return))
            | (claims & ~old_enough_for_all)
            | possible_parent
        )
        one_family = where(
            home.any(related_child & has_parent_ids(person, year)),
            ids_show_one_unit(person, links, related_child, outside),
            where(home.any(counted_children), home.any(parent), looks_like_one),
        )
        several = home.sum(related_child) > 1
        # A minor with a tax return of their own isn't among the children here. By law
        # the minor can still be a child of somebody's unit, and the minor's own child
        # may be left out of it (ESA Policy Manual, PDF pages 97 and 104).
        # Alone with the child, the minor is the head of the unit.
        minor_filer = home.any(filer & (age < CHILD_AGE_LIMIT)) & (home.sum(~child) > 1)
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
            | ids_show_one_unit(person, links, unrelated_child, outside)
        )
        # The model has unrelated dependents in General Assistance only, pregnant or
        # not.
        counts = where(unrelated, in_gac_unit, in_tanf_unit) & ~outside
        return benefits * counts
