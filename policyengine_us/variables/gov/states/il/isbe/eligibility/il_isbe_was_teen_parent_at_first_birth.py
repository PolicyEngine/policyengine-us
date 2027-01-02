from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import entered_values, reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


def isbe_parent(person, period):
    """Use Core's filled parent entries only in households that supplied one."""
    entries = entered_values(person, "is_parent", period)
    parent = person("is_parent", period)
    if entries is None:
        return parent
    answered = np.array([value is not None for value in entries])
    inferred = (person("own_children_in_household", period) > 0) | (
        linked_child_count(person, period) > 0
    )
    return where(person.household.any(answered), parent, inferred)


def says_no_own_child(person, period):
    """People whose own entries say that no child at home is theirs.

    Once one person has an entry, Core stores a zero or false for everybody
    else, so this reads each person's own row. Data without rows can't show
    who answered, so there nobody says no.

    - is_parent as false says no, unless own_children_in_household is positive.
    - policyengine.org can store a zero in own_children_in_household for
      everybody. A zero says no only if somebody else at home has no entry or
      a positive one. The positive one isn't enough if the person is entered
      as a parent.
    """
    own_children = person("own_children_in_household", period)
    parent = entered_values(person, "is_parent", period)
    count = entered_values(person, "own_children_in_household", period)
    if parent is None or count is None:
        return person.filled_array(False)
    not_parent = np.array([value is not None and not value for value in parent])
    is_parent = np.array([bool(value) for value in parent])
    counted = np.array([value is not None for value in count])
    someone_blank = person.household.any(~counted)
    someone_positive = person.household.any(own_children > 0)
    zero = counted & (someone_blank | (someone_positive & ~is_parent))
    return (own_children == 0) & (not_parent | zero)


def teens_at_first_birth(spm_unit, period, parameters):
    """People in the unit whose first birth was before the teen parent age."""
    person = spm_unit.members
    age = person("age", period)

    # A linked firstborn can be an adult, and their parent can be a dependent.
    oldest_linked_child_age = np.full_like(age, -np.inf)
    first, second = co_resident_parent_indices(person, period)
    close_links = np.zeros(person.count, dtype=int)
    for parent_indices in (first, second):
        children = np.flatnonzero(parent_indices >= 0)
        parents = parent_indices[children]
        # A stepchild near the parent's age or older cannot establish a
        # birth age.
        valid = age[parents] - age[children] >= PARENT_AGE_GAP
        np.maximum.at(oldest_linked_child_age, parents[valid], age[children[valid]])
        np.add.at(close_links, parents[~valid], 1)

    def oldest_possible_child_age(children):
        """The oldest of these children who could be each person's own."""
        oldest = np.full_like(age, -np.inf)
        for member in group_member_indices(person.spm_unit):
            possible_child = (
                (member >= 0) & children[member] & (age - age[member] >= PARENT_AGE_GAP)
            )
            oldest = where(possible_child, max_(oldest, age[member]), oldest)
        return oldest

    # Estimate only for minors without IDs. A different child's missing
    # or nonresident parent does not settle this child's parentage.
    filer = person("is_tax_unit_head_or_spouse", period)
    # Once one person has an entry, Core stores false for everybody else. A
    # blank keeps the variable's own rule, the age.
    child = where(
        reported(person, "is_child", period), person("is_child", period), age < 18
    )
    minor = child & ~filer
    has_ids = has_parent_ids(person, period)
    unlinked_child = minor & ~has_ids

    # Never assign a child without IDs to both filers. Among several
    # candidate filers, use the oldest tax unit head's age. Someone who
    # says that no child here is theirs is no candidate.
    parent = isbe_parent(person, period)
    own_children = person("own_children_in_household", period)
    linked = linked_child_count(person, period)
    candidate = where(
        spm_unit.project(spm_unit.any(parent)),
        parent & ((linked == 0) | (own_children > linked)),
        filer,
    )
    is_head = person("is_tax_unit_head", period)
    possible_parent_filer = filer & ~says_no_own_child(person, period)
    possible = candidate & possible_parent_filer
    several = spm_unit.project(spm_unit.sum(possible) > 1)
    oldest_head = spm_unit.project(
        spm_unit.max(where(possible & is_head, age, -np.inf))
    )
    use_proxy = possible & (~several | (is_head & (age == oldest_head)))
    oldest_child_age = max_(
        oldest_linked_child_age,
        where(use_proxy, oldest_possible_child_age(unlinked_child), -np.inf),
    )

    # IDs that name one absent parent leave the other parent open. The
    # child counts as this person's if own_children_in_household covers
    # every minor here who could be theirs, including one whose only named
    # parent is another adult here. If the unit has no such count and no
    # link, estimate as for a child without IDs.
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    names_two = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    open_child = minor & has_ids & ~names_two & (first < 0) & (second < 0)
    could_be_theirs = linked
    possible_filers = np.zeros_like(linked)
    row = np.arange(person.count)
    for member in group_member_indices(person.spm_unit):
        possible_filers += (
            (member >= 0)
            & possible_parent_filer[member]
            & (age[member] - age >= PARENT_AGE_GAP)
        )
        could_be_theirs = could_be_theirs + (
            (member >= 0)
            & (minor & ~names_two)[member]
            & (first[member] != row)
            & (second[member] != row)
            & (age - age[member] >= PARENT_AGE_GAP)
        )
    count_covers_all = own_children >= could_be_theirs
    # Only one filer is old enough and hasn't ruled out parenthood.
    # Their count must cover every possible child.
    only_one_filer = unlinked_child & (possible_filers == 1)
    oldest_child_age = max_(
        oldest_child_age,
        where(
            filer & (own_children > 0) & count_covers_all,
            oldest_possible_child_age(only_one_filer),
            -np.inf,
        ),
    )
    nothing_entered = ~spm_unit.project(spm_unit.any((own_children > 0) | (linked > 0)))
    counts = count_covers_all | (nothing_entered & use_proxy)
    oldest_child_age = max_(
        oldest_child_age,
        where(counts, oldest_possible_child_age(open_child), -np.inf),
    )

    # No tax role points to a parent whom somebody claims as a dependent.
    # Linked children less than the minimum gap younger leave their count.
    # The estimate uses the rest if it covers everybody at home at least
    # that much younger, grown-ups included. Whoever names two other parents
    # or shares a named parent with this person is somebody else's child.
    younger = np.zeros(person.count, dtype=int)
    oldest_counted = np.full_like(age, -np.inf)
    for member in group_member_indices(person.household):
        others_child = names_two[member]
        for parent in (parent_1, parent_2):
            others_child |= (parent != 0) & (
                (parent_1[member] == parent) | (parent_2[member] == parent)
            )
        own_link = (first[member] == row) | (second[member] == row)
        possible_child = (
            (member >= 0)
            & (age - age[member] >= PARENT_AGE_GAP)
            & (own_link | ~others_child)
        )
        younger = younger + possible_child
        oldest_counted = where(
            possible_child & minor[member],
            max_(oldest_counted, age[member]),
            oldest_counted,
        )
    count_left = own_children - close_links
    dependent_parent = ~filer & (count_left > 0) & (count_left >= younger)
    oldest_child_age = max_(
        oldest_child_age, where(dependent_parent, oldest_counted, -np.inf)
    )

    # The interview covers firstborns living elsewhere and supersedes links.
    reported_age = person("il_isbe_reported_age_at_first_birth", period)
    age_at_first_birth = where(reported_age >= 0, reported_age, age - oldest_child_age)
    p = parameters(period).gov.states.il.isbe.age_threshold
    return (age_at_first_birth >= 0) & (age_at_first_birth < p.teen_parent)


class il_isbe_was_teen_parent_at_first_birth(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Parent was a teen at birth of first child"
    definition_period = YEAR
    reference = (
        "https://www.isbe.net/Documents/Prevention-Initiative-Eligibility-Form.pdf#page=3",
        "https://www.isbe.net/Documents/pdg-eg-grant-enrollment-form.pdf#page=2",
    )
    defined_for = StateCode.IL

    # Match the first modeled threshold year. ISBE does not specify the
    # start date or the under-20 proxy borrowed from IDHS Teen Parent Services.
    def formula_2015(spm_unit, period, parameters):
        return spm_unit.any(teens_at_first_birth(spm_unit, period, parameters))
