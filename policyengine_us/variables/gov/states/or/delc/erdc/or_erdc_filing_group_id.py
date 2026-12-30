from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
    unlinked_parent,
)

# A modeling choice, not a rule: someone at least this many years older could
# be a person's parent. It only helps to tell whose child a count refers to.
PARENT_AGE_GAP = 15
# Also a modeling choice: a dependent at least this many years older than a
# child is taken for a grandparent, such as the filer's mother.
GRANDPARENT_AGE_GAP = 60


def spread_lowest(values, links):
    """Give everyone in a linked family the family's lowest value."""
    values = values.copy()
    while True:
        previous = values.copy()
        for left, right in links:
            np.minimum.at(values, left, values[right])
            np.minimum.at(values, right, values[left])
        if np.array_equal(previous, values):
            return values


def entered_as_spouse(person, year):
    """Whether an entry, and not only the age, shows the spouse on a return."""
    simulation = person.simulation
    shown = person.tax_unit("tax_unit_roles_supplied", year)
    if has_input_for_period(simulation, "is_tax_unit_spouse", year):
        shown = np.ones(person.count, dtype=bool)
    if has_input_for_period(simulation, "filing_status", year):
        status = person.tax_unit("filing_status", year)
        shown = shown | (status == status.possible_values.JOINT)
    return shown & person("is_tax_unit_spouse", year)


def own_child_links(person, year, child, young, included, tax_head, partner, family):
    """Find the children that own_children_in_household can refer to.

    The input says how many children a person lives with, not which ones.
    ``child`` leaves out married people. ``young`` is the age test alone.
    ``tax_head`` and ``partner`` are the rows of the head of each person's
    return and of each person's spouse, or -1 outside the SPM unit. ``family``
    is one number for people whom returns, ids and marriages link.

    Return (row, applies) pairs that join a person to own children, and the
    people whose count has more than one reading.
    """
    rows = np.arange(person.count)
    members = list(group_member_indices(person.spm_unit))
    age = person("age", year)
    filer = person("is_tax_unit_head_or_spouse", year)
    count = person("own_children_in_household", year)
    first, second = co_resident_parent_indices(person, year)
    linked = (first >= 0) | (second >= 0)
    known = where(first >= 0, first, where(second >= 0, second, tax_head))
    one_id_open = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    # OAR 414-175-0015(2)(e): a minor parent may apply for her own child. A
    # young parent who isn't on an adult's return is taken to do so.
    young_parent = young & (
        person("is_parent", year) | (filer & person.tax_unit.any(child & ~filer))
    )
    applies_alone = young_parent & ((tax_head == rows) | (tax_head < 0))

    def could_be_own(member):
        named = (first[member] == rows) | (second[member] == rows)
        return (member >= 0) & one_id_open[member] & ~named & (age[member] < age)

    def old_enough(member):
        return age - age[member] >= PARENT_AGE_GAP

    def on_return_with(member):
        same_return = (tax_head >= 0) & (tax_head[member] == tax_head)
        return same_return & ~filer[member]

    # These people fill a count first, beside the children whose ids name the
    # person: dependents on the return that the person files, and a young
    # parent who applies for her own child.
    fills = [
        could_be_own(member)
        & old_enough(member)
        & ((filer & on_return_with(member)) | applies_alone[member])
        for member in members
    ]
    left = count - linked_child_count(person, year) - sum(fills)

    # A married couple are both parents of a child they list, or whose id
    # names one of them, when their counts cover the children they list.
    covers = (count > 0) & (left >= 0)
    mate = where(known >= 0, partner[known], -1)
    parents_shown = (mate >= 0) & (linked | covers[known]) & covers[mate]
    # They can also be the child's grandparents, when someone with a count
    # left over is young enough to be the child of both.
    for member in members:
        applies = (
            (left > 0)
            & could_be_own(member)
            & ~linked[member]
            & (age[known[member]] - age >= PARENT_AGE_GAP)
            & (age[mate[member]] - age >= PARENT_AGE_GAP)
        )
        parents_shown[member[applies]] = False

    # Sort the other people whom the rest of the count can mean.
    open_children, closed_children, nearby, grown = [], [], [], []
    rival = np.zeros(person.count, dtype=bool)
    rival_of_peer = np.zeros(person.count, dtype=bool)
    for member, fill in zip(members, fills):
        possible = could_be_own(member) & ~fill & included[member]
        elsewhere = family[member] != family
        # A dependent's count can also mean the filer, such as a man who lists his
        # mother and her other child.
        own_filer = ~filer & (tax_head >= 0) & (tax_head[member] == tax_head)
        own_filer = own_filer & filer[member]
        grown.append(
            possible & ~child[member] & old_enough(member) & (elsewhere | own_filer)
        )
        possible = (
            possible
            & child[member]
            & (filer | (age - age[member] < GRANDPARENT_AGE_GAP))
        )
        closed = parents_shown[member] & elsewhere
        closed_children.append(possible & closed)
        open_children.append(possible & ~closed)
        nearby.append(
            possible & ~closed & old_enough(member) & ~filer & on_return_with(member)
        )
        # A child in another family whose other parent this person can be, and
        # whether that child's parent is too old to be this person's child.
        other = possible & ~closed & elsewhere
        peer = (known[member] >= 0) & (age - age[known[member]] < PARENT_AGE_GAP)
        rival = rival | other
        rival_of_peer = rival_of_peer | (other & peer)
    # Look for a dependent's own child on the same return first.
    more = left > sum(nearby)
    open_children = [
        applies & (near | more) for applies, near in zip(open_children, nearby)
    ]
    elsewhere = np.zeros(person.count, dtype=bool)
    lowest = np.full(person.count, person.count)
    highest = np.full(person.count, -1)
    for member, applies in zip(members, open_children):
        elsewhere = elsewhere | (applies & (family[member] != family))
        lowest = where(applies, np.minimum(lowest, family[member]), lowest)
        highest = where(applies, np.maximum(highest, family[member]), highest)
    # The count can only mean children when no adult can be the person's child.
    # Then it is certain that they belong together when the count covers all of
    # the children, or when all of them are in one family.
    certain = (sum(grown) == 0) & ((sum(open_children) <= left) | (lowest == highest))
    # A couple's own child only comes in question when nobody else explains it.
    unexplained = left > sum(open_children) + sum(grown)
    unclear = (left > 0) & (
        (elsewhere & ~certain) | (unexplained & (sum(closed_children) > 0))
    )
    # A grown dependent on the person's return can be a brother or a sister, not
    # a child. When only this dependent fills the count and it can also mean a
    # child in another family, it has more than one reading. A dependent who is
    # a parent is taken for the person's own child, unless the other child's
    # parent is too old to be one as well, or the count is higher than the number
    # of grown people at home who can be the person's children.
    parent = person("is_parent", year)
    grown_fills = [fill & ~young[member] for member, fill in zip(members, fills)]
    # A minor there can be another dependent's child, such as a niece beside her
    # mother. Another dependent who has a child and is less than 15 years younger
    # than the person can be a sister or a partner. The minor then counts like a
    # grown dependent. A dependent who is old enough to be the person's parent
    # needs a second child, because the first one is the person. An id that names
    # the other dependent as the minor's parent shows it at any age.
    has_children = np.maximum(count, linked_child_count(person, year))
    other_age = np.full(person.count, -np.inf)
    for member in members:
        first_is_person = age[member] - age >= PARENT_AGE_GAP
        applies = (
            (member >= 0)
            & on_return_with(member)
            & (has_children[member] > first_is_person)
        )
        other_age = where(applies, np.maximum(other_age, age[member]), other_age)

    def named_parent(member):
        named = np.zeros(person.count, dtype=bool)
        for parent_row in (first[member], second[member]):
            near = age - age[parent_row] < PARENT_AGE_GAP
            named = named | ((parent_row >= 0) & on_return_with(parent_row) & near)
        return named

    could_be_hers = age - other_age < PARENT_AGE_GAP
    of_dependent = [
        fill
        & young[member]
        & on_return_with(member)
        & (
            named_parent(member)
            | (could_be_hers & (other_age - age[member] >= PARENT_AGE_GAP))
        )
        for member, fill in zip(members, fills)
    ]
    without_ids = left + sum(fills)
    only_these = left + sum(grown_fills) + sum(of_dependent) > 0
    too_many = without_ids > sum(grown) + sum(grown_fills)
    parent_in_doubt = rival_of_peer | (rival & too_many)
    doubt = rival & only_these
    in_doubt = sum(
        (fill & where(parent[member], parent_in_doubt, doubt)) | (minor & doubt)
        for member, fill, minor in zip(members, grown_fills, of_dependent)
    )
    unclear = unclear | ((without_ids > 0) & (left <= 0) & (in_doubt > 0))
    links = [
        (member, applies & (left > 0) & certain)
        for member, applies in zip(members, open_children)
    ]
    # The head of a return is linked to the children it lists. Another filer there
    # can be a parent too, also without a shared marital unit, such as a father who
    # isn't married to the mother or a daughter on her mother's return. A count
    # above the number of children whose ids name this filer means the others there.
    more_than_named = filer & (count > linked_child_count(person, year))
    links += [
        (member, fill & child[member] & more_than_named & on_return_with(member))
        for member, fill in zip(members, fills)
    ]
    return links, unclear


def filing_group_links(person, period):
    """Link the people of each family, and show where the entries are unclear.

    Return (rows, rows) pairs, and whether each person's SPM unit is kept
    together because the entries can't tell who belongs to the filing group.
    """
    year = period.this_year
    unit = person.spm_unit
    entered = person("or_erdc_filing_group_override", period)
    child = person("or_erdc_filing_group_child", period)
    young = person("or_erdc_under_child_age_limit", period)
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
    # An entered place on the return or an entered joint return shows a couple too
    # when their marital units are apart. A place that only the ages suggest
    # doesn't: a mother's younger brother gets the same one.
    filing_spouse = entered_as_spouse(person, year) & ~head
    spouse_row = person.tax_unit.max(where(filing_spouse, rows, -1)).astype(int)
    on_return = where(filing_spouse, tax_head, where(head, spouse_row, -1))
    spouse = where(couple, spouse, on_return)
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

    join([(tax_head, child), (first, child), (second, child), (spouse, spouse >= 0)])
    # OAR 414-175-0015(2)(d)(C) adds any parent of a child in the group.
    # Assumption: a second adult with no parent id, spouse or own child
    # count entered isn't a parent, and stays outside the group.
    family = spread_lowest(rows, links)
    own_children, unclear = own_child_links(
        person, year, child, young, entered != 0, tax_head, spouse, family
    )
    join(own_children)
    # A child may be on the return of someone outside the unit, and an
    # unborn child's other parent, whom OAR 414-175-0015(2)(d)(D) adds,
    # isn't an input. Nothing then tells who belongs with them either. An
    # entered number places a person.
    pregnant = person("is_pregnant", year) & (spouse < 0)
    # is_parent alone doesn't say whose parent someone is.
    count = person("own_children_in_household", year)
    of_nobody = unlinked_parent(person, year) & (count == 0)
    unclear = (unclear | (child & ~placed) | pregnant | of_nobody) & (entered < 0)
    # With no child count, parent id or number for anyone, nothing tells whether
    # a second adult is the other parent, so everyone stays in one group.
    together = unit.any(unclear) | ~unit("or_erdc_family_entered", period)
    join([(member, together) for member in group_member_indices(unit)])
    return links, together


class or_erdc_filing_group_id(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC filing group number within the SPM unit"
    documentation = (
        "Numbers the families that apply separately. When nobody in the SPM unit "
        "has a child count, a parent id or an entered group number, everyone is "
        "one group and the tax filers are the caretakers. Enter own children or "
        "parent ids to separate families. A child is then grouped with "
        "the head of the return that lists the child, the parents whom "
        "parent_1_id and parent_2_id name, a parent known from "
        "own_children_in_household, and these people's spouses. A shared "
        "marital unit, an entered place on the return or an entered joint return "
        "shows a spouse. A joint return alone doesn't identify which adult is "
        "the spouse, so ages decide. If another adult is on the return, or "
        "the spouse is under 19 or a full-time student under 24, enter "
        "is_tax_unit_spouse for the spouse or put the couple in one marital "
        "unit. When marital units are entered, a place that only the "
        "ages suggest doesn't show a spouse. A married "
        "person isn't a child here, whatever the age. Any other "
        "adult is not taken for a parent and stays outside the group, even "
        "one who might be the child's other parent, until that adult's own "
        "child count or parent ids show it. A young parent who heads the return that "
        "lists her child applies for herself, unless an id names her own "
        "parent at home. A child count means the children on the person's own "
        "return first. This holds for both filers there, such as a mother and a "
        "father who aren't married, or a grandmother and her daughter. "
        "A grown dependent there can also be a brother or a sister, "
        "and a minor there can be the child of another dependent. The count is "
        "then unclear when a child on another return can explain it "
        "too. A married couple are taken for both parents when their "
        "counts cover the children they list. A dependent at least 60 years "
        "older than a child is taken for a grandparent. When a child count "
        "still has more than one reading, someone is entered as a parent "
        "without a child count or an id, a child has no parent shown at "
        "home, or a pregnancy has no spouse entered, everyone in the SPM unit "
        "is one group and the tax filers are the caretakers. For example, an "
        "id names a mother of 30, and an adult of 46 with a child count can "
        "be the father or a grandfather. Or a mother of 30 lists her child, "
        "and the count of a woman of 55 can mean the mother or the child. So "
        "a grandmother with a child count is often in the group. Enter parent "
        "ids or or_erdc_filing_group_override to separate them. A worker 15 "
        "years older than a student can be a relative or the child's other "
        "parent. With separate returns and marital units, name the student "
        "in parent_1_id and the other parent, if present, in parent_2_id. "
        "Alternatively give each applicant the same positive group number "
        "and enter zero for a relative outside the application."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        entered = person("or_erdc_filing_group_override", period)
        care = person("or_erdc_eligible_child", period) & (entered != 0)
        billed = care & (person("pre_subsidy_childcare_expenses", period) > 0)
        # Without reported charges, use potential applicants for the
        # stand-alone income and copay tests.
        applicant = where(unit.any(billed), billed, care)
        rows = np.arange(person.count)
        links, _ = filing_group_links(person, period)
        # Propagate the first applying child's row through each connected
        # family. A child shared by two parents joins their groups.
        group = spread_lowest(where(applicant, rows, person.count), links)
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


class or_erdc_filing_group_unclear(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Oregon ERDC entries don't show who belongs to the filing group"
    documentation = (
        "True when or_erdc_filing_group_id keeps everyone in the SPM unit "
        "together because nobody has a child count, a parent id or a group "
        "number, a child count has more than one reading, someone is entered as "
        "a parent without a child count or an id, a child has no parent "
        "shown at home, or a pregnancy has no spouse entered. The tax filers are "
        "the caretakers then. With no family entries, school hours can count "
        "and a working filer with a disability can limit overlap when another "
        "studies. With ambiguous family entries, work hours apply. If several "
        "filers live there and all have a disability, those hours are zero. "
        "Care is then only paid when a child count, a parent id or is_parent is "
        "entered, "
        "nobody gets cash assistance, each child in paid care is on the return "
        "of a filer who works, no other parent at home is free, and the income "
        "of everyone who could be a caretaker is below the limit for two. Enter "
        "parent ids to show who belongs together."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(spm_unit, period, parameters):
        _, together = filing_group_links(spm_unit.members, period)
        return spm_unit.any(together)
