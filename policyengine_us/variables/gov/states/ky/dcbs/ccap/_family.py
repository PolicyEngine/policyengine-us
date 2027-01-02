"""Kentucky CCAP family relationships and reports for the determination month."""

import numpy as np

from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_has_parent_ids,
    linked_child_count,
    possible_parent,
)


def monthly_report(person, name, period, stored):
    """Read a person's month first, then that person's year, else the default.

    Core dispatches a year's array to months together. In a mixed situation
    that can propagate another row's monthly value or erase an annual one.
    Use the original rows when available, as for itemized child care bills.
    Direct arrays already give a value for every person.
    """
    values = entered_values(person, name, period)
    if values is None:
        return stored
    return np.asarray([0 if x is None else x for x in values], dtype=np.int32)


def protection_marks(person, period):
    """Carry each person's foster status forward until their next answer."""
    name = "is_in_foster_care"
    foster = person("is_in_foster_care", period)
    simulation = person.simulation
    inputs = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    if len(inputs) > 1:
        # Core carries the latest whole array. In sparse household records
        # a blank in a later array must not cancel an earlier true answer.
        for when in sorted(inputs, key=lambda p: p.start):
            if when.start > period.start:
                break
            answers = entered_values(person, name, when)
            if answers is not None:
                supplied = np.array([x is not None for x in answers])
                foster = np.where(supplied, np.asarray(answers, dtype=bool), foster)
    # Section 5 covers the applicant's family, not unrelated residents.
    member = person("ky_ccap_is_family_member", period)
    services = person("receives_or_needs_protective_services", period.this_year)
    # A foster child may have a separate return with no adult claimant.
    adult = person("age_in_month", period) >= 18
    child_only_return = ~person.tax_unit.any(adult)
    return (member & (foster | services)) | (foster & child_only_return)


def care_role(person, period):
    name = "ky_ccap_is_applicant_or_responsible_adult"
    stored = person("ky_ccap_is_applicant_or_responsible_adult", period)
    return monthly_report(person, name, period, stored)


def spouse_of(person, year, selected):
    """A resident joint filer, or a separately filing cohabiting spouse.

    A shared marital unit alone cannot establish a spouse. Parent IDs also
    veto a head/spouse pairing inferred from age on the same return.
    """
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.household.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    row = np.arange(person.count)
    tax = person.tax_unit
    joint_partner = np.where(
        head, tax.max(np.where(spouse, row, -1)), tax.max(np.where(head, row, -1))
    )
    # The tax-unit flag confirms marriage for a pair filing separately.
    separate = head & tax("cohabitating_spouses", year)
    pair = person.marital_unit
    other = pair.max(np.where(separate & selected, row, -1))
    split = separate & (pair.nb_persons() == 2) & (pair.sum(separate) == 2)
    partner = np.where(split, other, joint_partner).astype(int)
    return (
        (head | spouse)
        & (partner >= 0)
        & (partner != row)
        & (home[partner] == home)
        & (first != partner)
        & (second != partner)
        & (first[partner] != row)
        & (second[partner] != row)
        & selected[partner]
    )


def family_index(person, period):
    """Use the child's SPM unit for a linked caregiver in a split home.

    When children live in different units, combine them only if they all
    name the same parent. If they all name the same two parents, who live in
    different units, one of the two units takes the whole family. A parent who
    joins another unit brings their other children until their 19th birthday.
    """
    year = period.this_year
    own = person.spm_unit.reference_entity.members_entity_id
    child = person("ky_ccap_eligible_child", period)
    home = person.household
    target = home.max(np.where(child, own, -1))
    unique = target == home.min(np.where(child, own, np.inf))
    links = linked_child_count(person, year, child)
    linked = links > 0
    role = care_role(person, period)
    local = person.spm_unit.any(child)
    applicant = (role == 1) | (linked & (role != 2))
    filer = person("is_tax_unit_head_or_spouse", year)
    partner = spouse_of(person, year, applicant | (local & filer & (role != 2)))
    joins = applicant | (partner & (role != 2))
    first, second = co_resident_parent_indices(person, year)
    joins |= (person("age_in_month", period) < 19) & (
        ((first >= 0) & joins[first]) | ((second >= 0) & joins[second])
    )
    index = np.where(unique & ~local & joins, target, own)
    shared = local & applicant & (links == home.sum(child))
    anchor = home.max(np.where(shared, own, -1))
    clear = anchor >= 0
    return np.where(~unique & clear & (child | joins), anchor, index).astype(int)


def family_rows(person, period):
    # Outside Kentucky the structural index is undefined. Keep those
    # people in their own units instead of projecting them onto row zero.
    index = person("ky_ccap_family_index", period)
    own = person.spm_unit.reference_entity.members_entity_id
    return np.where(index >= 0, index, own)


def family_total(spm_unit, period, values):
    """Reduce person values once, including a parent in a separate SPM unit."""
    index = family_rows(spm_unit.members, period)
    return np.bincount(index, weights=values, minlength=spm_unit.count)


def counted_family_size(spm_unit, period):
    """Count the family from its members."""
    # Preserve a supplied size for members missing from a partial roster.
    # An entered zero elsewhere cannot erase this family's members.
    size = spm_unit("spm_unit_size", period.this_year)
    unlisted = np.maximum(size - spm_unit.nb_persons(), 0)
    member = spm_unit.members("ky_ccap_is_family_member", period)
    return family_total(spm_unit, period, member) + unlisted


def care_family_size(spm_unit, period):
    """The family size, counted where another family's entry left a zero."""
    size = spm_unit("ky_ccap_family_size", period)
    return np.where(size > 0, size, counted_family_size(spm_unit, period))


def family_care_days(spm_unit, period, days):
    """Charge for overlapping days only once across all siblings."""
    index = family_rows(spm_unit.members, period)
    maximum = np.zeros(spm_unit.count)
    np.maximum.at(maximum, index, days)
    return maximum


def family_count(person, period, flag):
    """Project a family condition back to its members."""
    index = family_rows(person, period)
    return np.bincount(index, weights=flag)[index]


def shares_child_with_filer(person, year, child, filer):
    """Whether an eligible child names both this person and a filer as parents."""
    first, second = co_resident_parent_indices(person, year)
    both = child & (first >= 0) & (second >= 0)
    rows = np.arange(person.count)
    return np.isin(rows, first[both & filer[second]]) | np.isin(
        rows, second[both & filer[first]]
    )


def parents(person, period, role, child):
    """Identify parents before estimating the applicant from filing roles."""
    year = period.this_year
    links = linked_child_count(person, year, child)
    linked = links > 0
    available = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    candidate = possible_parent(person, year) & (role != 2)
    tax = person.tax_unit
    filer = person("is_tax_unit_head_or_spouse", year)

    # A claiming grandparent's count can describe the dependent parent, who is
    # then younger than a filer. A claimed grandparent's own count describes
    # the filer. Count a further child only if the dependent parents cannot
    # explain all eligible children.
    age_years = person("age", year)
    oldest_filer = tax.max(np.where(filer, age_years, 0))
    younger = age_years + PARENT_AGE_GAP <= oldest_filer
    dependent_parent = ~filer & ((candidate & younger) | linked | (role == 1))
    claims_parent = filer & tax.any(dependent_parent)
    counts = person("own_children_in_household", year)
    explained = tax.sum(dependent_parent * np.maximum(counts, np.maximum(links, 1)))
    own_child = tax.sum(child) > explained
    local_child = tax.any(child & available & ~candidate)
    local = candidate & local_child & (~claims_parent | own_child) & (filer | younger)
    # Sections 1(28) and 4(1)(a): a filer's grown child does not share
    # responsibility for the filer's own child unless they report role 1.
    # A claimed parent whom the child names beside the filer does.
    claiming_caregiver = claims_parent & (role != 2) & (linked | local)
    names_both = shares_child_with_filer(person, year, child, filer)
    excluded = dependent_parent & younger & ~names_both & tax.any(claiming_caregiver)
    known = (role == 1) | ((role != 2) & (linked | local) & ~excluded)
    # An unmarried filer can claim the child's other parent or, say, a sister.
    # If one of the two is known and only a child count describes the other,
    # that adult is unsettled. Their income and place in the family count. The
    # work test looks at whether their hours matter. An adult at least 12 years
    # younger than the filer counts as the filer's child, see above.
    # A child with a blank parent ID can name at most one caregiver. A parent
    # linked only to another child does not fill a place for this child.
    settled = known & ~younger
    first, second = co_resident_parent_indices(person, year)
    named = ((first >= 0) & settled[first]) | ((second >= 0) & settled[second])
    declared = tax.sum(settled & ~linked)
    open_place = child & available & (declared + named < 2)
    unsettled = (
        candidate
        & local_child
        & ~known
        & ~younger
        & (tax.sum(filer) == 1)
        & tax.any(settled)
        & tax.any(open_place)
    )

    # An unmarried co-parent may file separately. Only use an unexplained
    # own-child count for a single possible return with a parent slot open.
    unit = person.spm_unit
    tax_id = tax.reference_entity.members_entity_id
    one_return = unit.min(np.where(child, tax_id, np.inf)) == unit.max(
        np.where(child, tax_id, -np.inf)
    )
    open_child = child & available
    room = unit.any(open_child) & (family_count(person, period, known) < 2)
    other = candidate & ~tax.any(child) & ~claims_parent & one_return & room
    # A separate filer's blank report leaves a possible co-parent. An
    # entered zero, or a link explaining a grandparent's role, does not.
    age = person("age_in_month", period)
    youngest = unit.min(np.where(open_child, age, np.inf))
    identified = known | other
    identified |= (role == 0) & spouse_of(person, year, identified)
    # A calculator may fill every count with zero in an unreported home.
    positive = counts > 0
    evidence = person.household.any(positive) | household_has_parent_ids(person, year)
    answered = reported(person, "own_children_in_household", year) & evidence
    blank = ~answered & ~reported(person, "is_parent", year)
    # A child may name only the other parent. Keep the claiming filer
    # possible even when two caregivers are known on other returns. With both
    # IDs blank, the estimate from filing roles below stays.
    names_one = open_child & has_parent_ids(person, year)
    claimant = tax.any(names_one) & ~tax.any(identified)
    separate = ~tax.any(child) & (family_count(person, period, identified) < 2)
    # A grown sibling could still be a different child's parent. Exclude
    # the filer's whole return only if every child with a missing parent
    # ID shares the same parent with the filer.
    first, second = co_resident_parent_indices(person, year)
    open_links = linked_child_count(person, year, open_child)
    shared = np.maximum(
        np.where(first >= 0, open_links[first], 0),
        np.where(second >= 0, open_links[second], 0),
    )
    # Section 7(2) took effect August 17, 2016. September was the first
    # full month counting only the applicant and responsible adult.
    from_september_2016 = (period.start.year, period.start.month) >= (2016, 9)
    sibling = (
        from_september_2016
        & (shared > 0)
        & (shared == person.household.sum(open_child))
    )
    possible = (
        (role == 0)
        & filer
        & (claimant | separate)
        & ~tax.any(filer & sibling)
        & ~claims_parent
        & blank
        # A blank filer cannot rely on a spouse who declined this month.
        & ~tax.any(filer & (role == 2))
        & (linked_child_count(person, year) == 0)
        & (age >= 18)
        & (age >= youngest + PARENT_AGE_GAP)
    )
    return known, other | possible, unsettled


def unsettled_adult(person, period):
    """Whether only a child count describes a filer or an adult they claim."""
    child = person("ky_ccap_eligible_child", period)
    return parents(person, period, care_role(person, period), child)[2]


def open_filer(person, period, role, child, filer):
    """A filer who could be the other parent of a claimed parent's child."""
    # Section 7(2) counts the applicant and responsible adult. Estimate
    # responsibility only between the first full months of the two rules.
    if not (2016, 9) <= (period.start.year, period.start.month) < (2019, 6):
        return False

    year = period.this_year
    tax = person.tax_unit
    tax_id = tax.reference_entity.members_entity_id
    age = person("age_in_month", period)
    first, second = co_resident_parent_indices(person, year)
    named = np.maximum(first, second)
    blank_id = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    eligible = (
        child
        & blank_id
        & (named >= 0)
        & (age[named] >= 18)
        & ~filer[named]
        & (tax_id[named] == tax_id)
    )
    youngest = tax.min(np.where(eligible, age, np.inf))

    # As in parents(), an all-zero default is not a child-count report.
    counts = person("own_children_in_household", year)
    evidence = person.household.any(counts > 0) | household_has_parent_ids(person, year)
    answered = reported(person, "own_children_in_household", year) & evidence
    return (
        filer
        & (tax.sum(filer) == 1)
        & (role == 0)
        & ~tax.any(filer & (role == 2))
        & ~answered
        & ~reported(person, "is_parent", year)
        & (linked_child_count(person, year) == 0)
        & (age >= 18)
        & (age >= youngest + PARENT_AGE_GAP)
    )


def caregivers(person, period):
    year = period.this_year
    role = care_role(person, period)
    child = person("ky_ccap_eligible_child", period)
    known, other, unsettled = parents(person, period, role, child)
    adult = person("age_in_month", period) >= 18
    filer = person("is_tax_unit_head_or_spouse", year)
    unknown = role == 0

    # With no evidence use the ordinary tax filers for work. If all filers
    # opt out, the only remaining adult can be a dependent applicant.
    available = unknown & adult & ~child
    only_adult = available & (person.tax_unit.sum(available) == 1)
    fallback = unknown & (filer | only_adult)
    # Another child's unrelated tax return keeps its own fallback. A
    # separate co-parent adds to the applicant instead of displacing them.
    unlinked_child = (
        child & (person("parent_1_id", year) == 0) & (person("parent_2_id", year) == 0)
    )
    other_return = person.tax_unit.any(unlinked_child) & ~person.tax_unit.any(known)
    use_filers = (family_count(person, period, known) == 0) | other_return
    # A separate return without a child must pass the parent checks above.
    estimated = (
        fallback
        & use_filers
        & (person.tax_unit.any(child) | ~person.spm_unit.any(child))
    )
    primary = known | other | estimated
    return (
        primary
        | unsettled
        | open_filer(person, period, role, child, filer)
        | (unknown & spouse_of(person, year, primary))
    )
