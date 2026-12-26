from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)

# A modeling choice, not a rule: someone at least this many years older could
# be a person's parent. It only helps to tell whose child a count refers to.
PARENT_AGE_GAP = 15


def own_child_links(person, year, child, tax_head, partner):
    """List (row, applies) pairs that join a person to a possible own child.

    own_children_in_household says how many children a person lives with, not
    which ones. ``tax_head`` and ``partner`` are the rows of the head of each
    person's return and of each person's spouse, or -1 outside the SPM unit.

    These people fill the count first: children whose ids name the person,
    dependents whom the person or a spouse lists on a return, and a young
    parent who applies for her own child, when the person is old enough to be
    her parent. A dependent's own child is then looked for on the same return.
    A person with a count left over is joined to every younger child whose
    second parent isn't known, so families stay together when the entries
    can't tell which child it is.
    """
    rows = np.arange(person.count)
    age = person("age", year)
    filer = person("is_tax_unit_head_or_spouse", year)
    first, second = co_resident_parent_indices(person, year)
    linked = (first >= 0) | (second >= 0)
    known = where(first >= 0, first, where(second >= 0, second, tax_head))
    one_id_open = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    # Both parents are also known when the one known parent has a spouse.
    parent_missing = one_id_open & ~((known >= 0) & (partner[known] >= 0))
    # OAR 414-175-0015(2)(e): a minor parent may apply for her own child. A
    # young parent who isn't on an adult's return is taken to do so.
    young_parent = child & (
        person("is_parent", year) | (filer & person.tax_unit.any(child & ~filer))
    )
    applies_alone = young_parent & ((tax_head == rows) | (tax_head < 0))

    def could_be_own(member):
        named = (first[member] == rows) | (second[member] == rows)
        return (member >= 0) & one_id_open[member] & ~named

    def fills_count(member):
        head = tax_head[member]
        listed = (
            ~filer[member]
            & (age[member] < age)
            & (head >= 0)
            & ((head == rows) | (head == partner))
        )
        own_applicant = applies_alone[member] & (age - age[member] >= PARENT_AGE_GAP)
        return could_be_own(member) & (listed | own_applicant)

    def on_same_return(member):
        return (
            could_be_own(member)
            & ~filer
            & ~filer[member]
            & (tax_head >= 0)
            & (tax_head[member] == tax_head)
            & (age - age[member] >= PARENT_AGE_GAP)
        )

    left = person("own_children_in_household", year) - linked_child_count(person, year)
    for member in group_member_indices(person.spm_unit):
        left = left - fills_count(member)
    left_elsewhere = left
    for member in group_member_indices(person.spm_unit):
        left_elsewhere = left_elsewhere - on_same_return(member)

    links = []
    for member in group_member_indices(person.spm_unit):
        # When ids name one parent, an adult old enough to be that parent's
        # own parent isn't taken for the child's other parent.
        grandparent = linked[member] & (age - age[known[member]] >= PARENT_AGE_GAP)
        may_be_parent = (
            could_be_own(member)
            & child[member]
            & parent_missing[member]
            & (age[member] < age)
            & ~fills_count(member)
            & ~grandparent
        )
        missing = where(on_same_return(member), left, left_elsewhere) > 0
        links.append((member, may_be_parent & missing))
    return links


class or_erdc_filing_group_id(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC filing group number within the SPM unit"
    documentation = (
        "Numbers the families that apply separately. A child is grouped with "
        "the head of the return that lists the child, the parents whom "
        "parent_1_id and parent_2_id name, a parent known from "
        "own_children_in_household, and these people's spouses. Any other "
        "adult is not taken for a parent and stays outside the group, even "
        "one who might be the child's other parent, until own children or "
        "parent ids are entered. A young parent who heads the return that "
        "lists her child applies for herself, unless an id names her own "
        "parent at home. When the entries show a parent but not whose, leave "
        "a child without anyone at home, or show a pregnancy without a "
        "spouse, the people who could belong together are grouped together. "
        "Enter parent ids or or_erdc_filing_group_override to separate them."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(person, period, parameters):
        year = period.this_year
        unit = person.spm_unit
        entered = person("or_erdc_filing_group_override", period)
        child = person("or_erdc_filing_group_child", period)
        care = person("or_erdc_eligible_child", period) & (entered != 0)
        billed = care & (person("pre_subsidy_childcare_expenses", period) > 0)
        # Without reported charges, use potential applicants for the
        # stand-alone income and copay tests.
        applicant = where(unit.any(billed), billed, care)
        rows = np.arange(person.count)
        units = unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, year)
        # OAR 414-175-0015(2)-(3). The head of the return that lists a child
        # is taken for its caretaker, beside the parents whom ids name.
        # Marital units link spouses even across returns. Other children
        # follow the same links.
        head = person("is_tax_unit_head", year)
        tax_head = person.tax_unit.max(where(head, rows, -1)).astype(int)
        tax_head = where((tax_head >= 0) & (units == units[tax_head]), tax_head, -1)
        couple = person.marital_unit.nb_persons() == 2
        spouse = person.marital_unit.sum(rows).astype(int) - rows
        spouse = where(couple, spouse, -1)
        spouse = where((spouse >= 0) & (units == units[spouse]), spouse, -1)
        links = []
        placed = np.zeros(person.count, dtype=bool)

        def join(pairs):
            for target, applies in pairs:
                valid = (
                    applies
                    & (target >= 0)
                    & (units == units[target])
                    & (entered != 0)
                    & (entered[target] != 0)
                    & (target != rows)
                )
                links.append((rows[valid], target[valid]))
                placed[rows[valid]] = True
                placed[target[valid]] = True

        join([(tax_head, child), (first, child), (second, child), (spouse, couple)])
        # OAR 414-175-0015(2)(d)(C) adds any parent of a child in the group.
        # Assumption: a second adult with no parent id, spouse or own child
        # count entered isn't a parent, and stays outside the group.
        join(own_child_links(person, year, child, tax_head, spouse))
        # A child may be on the return of someone outside the unit, and an
        # unborn child's other parent, whom OAR 414-175-0015(2)(d)(D) adds,
        # isn't an input. Nothing then tells who belongs with them, so keep
        # them with every tax filer at home.
        pregnant = person("is_pregnant", year) & (spouse < 0)
        unplaced = (child & ~placed) | pregnant
        filer = person("is_tax_unit_head_or_spouse", year)
        at_home = where(unit.any(filer), filer, ~child)
        join(
            [
                (member, unplaced & at_home[member])
                for member in group_member_indices(unit)
            ]
        )

        # Propagate the first applying child's row through each connected
        # family. A child shared by two parents joins their groups.
        group = where(applicant, rows, person.count)
        while True:
            previous = group.copy()
            for left, right in links:
                np.minimum.at(group, left, group[right])
                np.minimum.at(group, right, group[left])
            if np.array_equal(previous, group):
                break
        # Rank distinct applications locally so other homes cannot affect
        # either the inferred numbers or an explicit membership input.
        rank = np.zeros(person.count, dtype=int)
        remaining = group < person.count
        number = 0
        while remaining.any():
            number += 1
            next_group = unit.min(where(remaining, group, person.count))
            selected = remaining & (group == next_group)
            rank[selected] = number
            remaining = remaining & ~selected
        inferred = where(unit.any(care), rank, 1)
        return where(entered >= 0, entered, inferred)
