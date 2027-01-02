from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


def own_parents(person, period):
    """Rows of the parents each person's ids name in their own SPM unit, or -1."""
    unit_id = person.spm_unit.reference_entity.members_entity_id
    return [
        np.where((parent >= 0) & (unit_id[parent] == unit_id), parent, -1)
        for parent in co_resident_parent_indices(person, period.this_year)
    ]


def independent_parents(spm_unit, period):
    """One row per unmarried parent applying with only their own children.

    Manual 4-C, page 53 (revised April 4, 2025). Use the first full
    benefit month covered by that edition. Keep a single budget when
    parentage is incomplete or another application or exclusion applies.
    """
    person = spm_unit.members
    parent = person("ia_fip_reported_caretaker_role", period)
    parent = parent == parent.possible_values.PARENT
    candidates = spm_unit.sum(parent) > 1
    if period.start.date < date(2025, 4, 4) or not candidates.any():
        return None

    year = period.this_year
    child = person("ia_fip_child_has_caretaker", period)
    first, second = own_parents(person, period)
    resident = np.maximum(first, second)
    absent = where(first >= 0, person("parent_2_id", year), person("parent_1_id", year))
    own = (
        ((first >= 0) ^ (second >= 0))
        & (absent != 0)
        & parent[resident]
        & (person("person_id", year)[resident] != absent)
    )
    # Half-siblings with the same absent parent still belong together.
    unit = spm_unit.members_entity_id
    rows = np.flatnonzero(child & own)
    rows = rows[np.lexsort((resident[rows], absent[rows], unit[rows]))]
    left, right = rows[:-1], rows[1:]
    tied = (
        (unit[left] == unit[right])
        & (absent[left] == absent[right])
        & (resident[left] != resident[right])
    )
    candidates[unit[left[tied]]] = False
    unmarried = (
        (person.marital_unit.nb_persons() == 1)
        & ~person("is_tax_unit_spouse", year)
        & ~person("is_separated", year)
    )
    applying = (
        parent & ~child & unmarried & (sum_of_own_children(person, period, child) > 0)
    )
    clear = (
        (applying | (child & ~parent & own))
        & person("ia_fip_group_member", period)
        & ~person("ia_fip_separate_applicant", period)
    )
    separate = candidates & ~spm_unit.any(~clear)
    # Unit-wide enrollment alone does not identify which family continues.
    enrolled = spm_unit("is_tanf_enrolled", period)
    has_recipient = spm_unit.any(person("ia_fip_is_recipient", period))
    separate = separate & (~enrolled | has_recipient)
    if not separate.any():
        return None
    # Neither an undivided balance nor an unsplit support entry tells
    # us how much to assign to each budget.
    cash = spm_unit("spm_unit_cash_assets", year)
    balances = add(person, year, ["bank_account_assets", "stock_assets", "bond_assets"])
    known = (cash == 0) | (cash == spm_unit.sum(balances).astype(np.float32))
    support = person("child_support_received", year) != 0
    separate = separate & known & ~spm_unit.any(support)
    if not separate.any():
        return None
    return parent & separate[unit]


def names_parent(person, period, selected):
    """Whether a person's ids name one of the selected people in the SPM unit."""
    first, second = own_parents(person, period)
    return ((first >= 0) & selected[first]) | ((second >= 0) & selected[second])


def sum_of_own_children(person, period, values):
    """Add up ``values`` over the people in the SPM unit whose ids name each person."""
    return sum(
        np.bincount(
            parent[parent >= 0], weights=values[parent >= 0], minlength=person.count
        )
        for parent in own_parents(person, period)
    )


def family_ids(person, unit=None):
    """Number the groups of people who share both a tax unit and an SPM unit.

    ``unit`` is another unit in place of the tax unit, such as the marital unit.
    """
    unit = person.tax_unit if unit is None else unit
    unit_id = unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity
    pair = unit_id.astype(np.int64) * spm_unit.count + spm_unit.members_entity_id
    return np.unique(pair, return_inverse=True)[1]


def lives_with_another(person, selected, unit=None):
    """Whether someone else in both the tax unit and the SPM unit is selected."""
    family = family_ids(person, unit)
    return np.bincount(family, weights=selected)[family] > selected


def oldest_in(group_ids, age):
    """The oldest person in each group, the first of them in a tie."""
    order = np.lexsort((-age, group_ids))
    _, first = np.unique(group_ids[order], return_index=True)
    oldest = np.zeros(len(age), dtype=bool)
    oldest[order[first]] = True
    return oldest


def without_adult_in_family(person, year):
    """Whether the people who share both units with a person include no adult."""
    adult = person("is_adult", year) | person("is_tax_unit_head_or_spouse", year)
    family = family_ids(person)
    return np.bincount(family, weights=adult)[family] == 0


def heads_household_of_child(person, year, child):
    """Whether a person heads the home of one of the selected children.

    That is the head of the child's tax unit or the head's spouse, if they live
    with the child, or else the oldest adult in both of the child's units. If
    neither is there, as when a parent elsewhere claims the child or the parent
    is a minor, it is the oldest person in the SPM unit.
    """
    filer = person("is_tax_unit_head_or_spouse", year)
    age = person("age", year)
    family = family_ids(person)
    filer_at_home = np.bincount(family, weights=filer)[family] > 0
    without_adult = without_adult_in_family(person, year)
    head = filer | (oldest_in(family, age) & ~filer_at_home & ~without_adult)
    unit = person.spm_unit.reference_entity.members_entity_id
    claimed_elsewhere = child & without_adult
    return (head & lives_with_another(person, child)) | (
        oldest_in(unit, age)
        & (person.spm_unit.sum(claimed_elsewhere) > claimed_elsewhere)
    )


def of_child_age(person, period, parameters):
    """Unmarried people of an age at which a child can get the grant."""
    age = person("ia_fip_age_at_month_start", period)
    married = (
        (person.marital_unit.nb_persons() > 1)
        | person("is_tax_unit_spouse", period.this_year)
        | person("is_separated", period.this_year)
    )
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("ia_fip_is_full_time_secondary_student", period)
    expects_to_finish = person("ia_fip_expects_to_complete_school_before_19", period)
    return (
        ~married
        # An unborn child is not a member of the family.
        & (age >= 0)
        & ((age < p.non_student) | ((age < p.student) & student & expects_to_finish))
    )


def in_another_family(person, period, child):
    """Children at home who aren't in the family of the first child there.

    Brothers and sisters, whole or half, are one family with their parents (rule
    441-41.28(1)"a"), and so can be a married couple with the children of each
    (manual 4-C, page 53). A child on SSI ties nobody together, because that child
    is not a dependent child (page 42). Children whose parents live elsewhere are
    another family than the own children of the relative at home (page 56).
    """
    year = period.this_year
    related = person("is_related_to_head_or_spouse", year)
    on_ssi = person("ia_fip_excluded_for_ssi", period)
    at_home = names_parent(person, period, np.ones(person.count, dtype=bool))
    # Nobody shows whose an unrelated child is whose ids name no parent at home.
    child = child & (related | at_home)
    unnamed = child & ~has_parent_ids(person, year)
    head = person("is_tax_unit_head_or_spouse", year)
    shared_units = family_ids(person)

    def beside(selected):
        return np.bincount(shared_units, weights=selected)[shared_units] > 0

    # Start with one child in each home, if possible one who isn't on SSI.
    unit = person.spm_unit.reference_entity.members_entity_id
    order = np.lexsort((on_ssi, ~child, unit))
    _, first = np.unique(unit[order], return_index=True)
    start = np.zeros(person.count, dtype=bool)
    start[order[first]] = True
    family = start = start & child
    while True:
        ties = family & child & (~on_ssi | start)
        wider = (
            is_or_is_married_to(person, family)
            | (sum_of_own_children(person, period, ties) > 0)
            | (head & beside(ties & unnamed))
            | (child & names_parent(person, period, family))
            | (unnamed & beside(head & family))
        )
        if np.array_equal(wider, family):
            return child & ~family
        family = wider


def can_apply_apart(person, period, child):
    """Parents who can get the grant without some of the other children at home.

    Two rules let them choose, although the home holds one family:

    - Rule 441-41.28(2)"b"(4) makes a married couple one group if the children of
      each get assistance. It "is not intended to mandate that an application for
      assistance be made for children who are not the natural or adoptive children of
      the applicant". So one of them can apply without the other, unless they share a
      dependent child (manual 4-C, page 53). A child on SSI isn't one (page 42).
    - By rule 441-41.28(2)"b"(2), a parent under 18 whose own parent at home "does not
      receive the FIP" is in the grant with their own children. From 18 on they count
      as an adult there. If their parent gets FIP, all of them are one group (manual
      4-C, pages 53 to 55).
    """
    dependent = child & ~person("ia_fip_excluded_for_ssi", period)
    marriage = family_ids(person, person.marital_unit)
    first, second = own_parents(person, period)
    of_both = (first >= 0) & (second >= 0) & (marriage[first] == marriage[second])
    has_child, shares_child, has_any_child = [
        sum_of_own_children(person, period, selected) > 0
        for selected in (dependent, dependent & of_both, child)
    ]
    spouse_has_child = lives_with_another(person, has_child, person.marital_unit)
    anyone = np.ones(person.count, dtype=bool)
    return (has_child & spouse_has_child & ~shares_child) | (
        child & has_any_child & names_parent(person, period, anyone)
    )


def younger_at_home(person, period, caretaker):
    """Who else at home could be a child, or a grown child, of these caretakers.

    That is anyone born who is younger than the oldest of them, but not a spouse.
    """
    age = person("ia_fip_age_at_month_start", period)
    return (
        (age >= 0)
        & (age < person.spm_unit.max(where(caretaker, age, -np.inf)))
        & ~is_or_is_married_to(person, caretaker)
    )


def is_or_is_married_to(person, selected):
    """Whether a person, or the spouse they share an SPM unit with, is selected."""
    unit_id = person.spm_unit.reference_entity.members_entity_id
    spouse_unit = person.marital_unit.max(np.where(selected, unit_id, -1))
    return selected | (spouse_unit == unit_id)


def parents_and_stepparents(person, period, child):
    """The parents and stepparents of these children, where no role is reported."""
    year = period.this_year
    # A caretaker needs a child of their own who can qualify the family.
    child = child & person("ia_fip_immigration_status_eligible_person", period)
    linked_parent = sum_of_own_children(person, period, child) > 0

    # A minor can head the unit and be the parent of a baby in it. The spouse
    # may file separately.
    unlinked_child = (
        child
        & ~has_parent_ids(person, year)
        & person("is_related_to_head_or_spouse", year)
    )
    presumed_parent = is_or_is_married_to(
        person,
        (~has_parent_ids(person, year) | person("is_parent", year))
        & heads_household_of_child(person, year, unlinked_child),
    )
    # Without marital units, the shared tax unit roles can pair an adult with
    # their own parent or child. The parent ids show that they aren't spouses.
    own_relative = names_parent(person, period, linked_parent) | (
        sum_of_own_children(person, period, linked_parent) > 0
    )
    stepparent = ~own_relative & is_or_is_married_to(person, linked_parent)
    parent = linked_parent | presumed_parent
    return parent, stepparent & ~parent


def lives_with_caretaker(person, period, parent):
    """Who lives with one of these parents, or with a relative who cares for them."""
    reported = person("ia_fip_reported_caretaker_role", period)
    r = reported.possible_values

    def another_in_unit(selected):
        # Minors who are parents or relatives aren't their own caretaker.
        return person.spm_unit.sum(selected) > selected

    has_ids = has_parent_ids(person, period.this_year)
    presumed_parent = ~has_ids & (
        lives_with_another(person, parent)
        | (without_adult_in_family(person, period.this_year) & another_in_unit(parent))
        | another_in_unit(reported == r.PARENT)
    )
    # The inputs don't say which child a specified relative cares for.
    relative = another_in_unit(
        (reported == r.INCLUDED_RELATIVE) | (reported == r.EXCLUDED_RELATIVE)
    )
    # Beside a FIP parent, a child whose ids don't name that parent is the
    # stepparent's own or someone else's, and stays out of the application.
    parent_in_unit = person.spm_unit.any(parent)
    stepparent = another_in_unit(reported == r.STEPPARENT) & ~(has_ids & parent_in_unit)
    # With only absent parents named and no FIP parent in the unit, the child
    # lives with the tax unit head, who is a relative outside the grant.
    year = period.this_year
    head = person("is_tax_unit_head_or_spouse", year) & (reported == r.NOT_REPORTED)
    kin = (
        has_ids
        & ~parent_in_unit
        & ~names_parent(person, period, np.ones(person.count, dtype=bool))
        & person("is_related_to_head_or_spouse", year)
        & lives_with_another(person, head)
    )
    return (
        names_parent(person, period, parent)
        | presumed_parent
        | relative
        | stepparent
        | kin
    )
