"""Identify Vermont caretakers separately for each resident child."""

import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    possible_parent,
)


def _resident_checks(group, home, candidates, need):
    """Does each person live with a candidate, and does any lack a need?"""
    row = np.arange(home.size)
    found = np.zeros(home.size, dtype=bool)
    missing_need = np.zeros_like(found)
    for member in group_member_indices(group):
        other = (member >= 0) & (member != row) & (home[member] == home)
        resident = other & candidates[member]
        found |= resident
        missing_need |= resident & ~need[member]
    return found, missing_need


def _resident_filer_roles(person, year, adult):
    # A computed couple can be just two adults selected by age. Accept a
    # positive head or spouse entry for this person, or their recorded role.
    # False padding in another return supplies no relationship evidence.
    role = person("tax_unit_role_input", year)
    roles = role.possible_values
    recorded = (role == roles.HEAD) | (role == roles.SPOUSE)
    # The constructor may complete a lone head when another return
    # supplies flags. Recognize that same sole head on a standalone return.
    sole_adult = adult & (person.tax_unit.sum(adult) == 1)
    head = person("is_tax_unit_head", year) & (
        sole_adult | has_input_for_period(person.simulation, "is_tax_unit_head", year)
    )
    spouse = person("is_tax_unit_spouse", year) & has_input_for_period(
        person.simulation, "is_tax_unit_spouse", year
    )
    return recorded | head | spouse


def caretaker_checks(person, period, child, adult, need):
    """Return person masks for a known caretaker and an unmet service need."""
    year = period.this_year
    home = person.household.reference_entity.members_entity_id
    status = person("vt_ccfap_primary_caretaker_status", period)
    primary = status == status.possible_values.PRIMARY_CARETAKER
    # A confirmed minor caretaker is not an additional child needing care.
    only_child = person.household.sum(child | (~adult & ~primary)) == 1
    excluded = only_child & (status == status.possible_values.NOT_PRIMARY_CARETAKER)
    filer = _resident_filer_roles(person, year, adult) & ~excluded
    claimant, claimant_missing = _resident_checks(person.tax_unit, home, filer, need)

    # Resolve both links in the household, even on separate returns. If
    # only one parent is identified, check that parent's resident co-filer.
    first, second = co_resident_parent_indices(person, year)
    linked = (first >= 0) | (second >= 0)
    parent_missing = ((first >= 0) & ~need[first]) | ((second >= 0) & ~need[second])
    parent = np.maximum(first, second)
    sole = (first >= 0) ^ (second >= 0)
    parent_missing |= sole & filer[parent] & claimant_missing[parent]

    # When the claimant lives elsewhere, a child count can identify the
    # parent of an only child. Sharing an SPM unit alone proves nothing.
    candidate = possible_parent(person, year) & ~excluded
    counted, counted_missing = _resident_checks(person.spm_unit, home, candidate, need)
    counted &= only_child & ~has_parent_ids(person, year)
    # An explicit guardian has a service obligation even on another return.
    guardian, guardian_missing = _resident_checks(
        person.household, home, primary & only_child, need
    )
    identified = linked | claimant | counted | guardian
    missing = np.where(
        linked, parent_missing, np.where(claimant, claimant_missing, counted_missing)
    )
    missing |= guardian_missing

    # CDD.1110 A.1.a.ii includes a resident spouse on either return.
    # On a shared return, ages alone do not establish a marriage.
    row = np.arange(person.count)
    tax = person.tax_unit.reference_entity.members_entity_id
    pair = person.marital_unit.nb_persons() == 2
    partner = np.where(pair, person.marital_unit.sum(row) - row, row).astype(int)
    not_primary = status == status.possible_values.NOT_PRIMARY_CARETAKER
    guessed = person.marital_unit("is_couple_inferred_from_ages", year)
    idle_spouse = (
        adult & ~need & pair & ((tax != tax[partner]) | ~guessed) & ~not_primary
    )
    # Without parent IDs, rely on the dependent's return only when the
    # couple are the only adults and no other caretaker is indicated.
    dependent = person("is_tax_unit_dependent", year)
    unnamed = ~has_parent_ids(person, year)
    only_couple = (
        dependent
        & unnamed
        & ~adult
        & (person.household.sum(adult) == 2)
        & ~person.household.any(candidate | primary)
    )
    shared_return = pair & ~guessed & adult[partner] & (tax == tax[partner])
    for member in group_member_indices(person.household):
        other = partner[member]
        at_home = (member >= 0) & (home[other] == home)
        named = (first == other) | (second == other)
        claims = ~linked & filer[other] & (tax == tax[other])
        claims |= only_couple & shared_return[member] & (tax == tax[other])
        blocked = child & at_home & idle_spouse[member] & (named | claims)
        identified |= blocked
        missing |= blocked

    # Separate returns alone do not establish that children have different
    # parents. Include every covered child, even one who stays home or
    # has a reported bill without a care schedule.
    if not np.any(child & missing):
        return identified, missing
    responsible = np.zeros_like(adult)
    known = np.zeros(person.count, dtype=int)
    grown = np.zeros(person.count, dtype=int)
    age = person("age", year)
    for member in group_member_indices(person.household):
        resident = (member >= 0) & (member != row)
        named = (first[member] == row) | (second[member] == row)
        claims = filer & (tax == tax[member]) & dependent[member]
        caretaker = named | (claims & ~linked[member])
        responsible |= resident & child[member] & caretaker
        # Count all known minors, including siblings who stay home.
        known += resident & ~adult[member] & (named | (claims & unnamed[member]))
        # CDD.1110 A.1.a.ii and A.1.c include a caretaker's spouse and the other
        # parent of a child in common.
        both_here = (first[member] >= 0) & (second[member] >= 0)
        in_common = resident & ~adult[member] & named & both_here & ~pair
        partner = np.where(in_common, first[member] + second[member] - row, partner)
        # A grown child or a young parent can explain a higher count.
        older = resident & (adult[member] | ~dependent[member])
        grown += older & (age >= age[member] + PARENT_AGE_GAP)

    idle = ~need & responsible
    count = person("own_children_in_household", year)
    # A minor without a count has only the children who are known.
    accounted_for = (count <= known) & (~adult | (count > 0))
    # A caretaker who counts more children than that shares one of the others.
    sharing = count > known + grown
    shares = ~linked & person.tax_unit.any(filer & sharing)
    for parent in (first, second):
        shares |= (parent >= 0) & sharing[parent]
    # An absent parent still fills a slot. A repeated ID does not.
    p1 = person("parent_1_id", year)
    p2 = person("parent_2_id", year)
    both_named = (p1 != 0) & (p2 != 0) & (p1 != p2)

    for member in group_member_indices(person.spm_unit):
        resident = (member >= 0) & (home[member] == home) & (member != row)
        other = partner[member]
        claims = ~linked & filer[other] & (tax == tax[other])
        caretaker = (first == other) | (second == other) | claims
        joint = (other != member) & (home[other] == home) & caretaker
        possible = shares | (~both_named & ~accounted_for[member])
        blocked = child & resident & idle[member] & (possible | joint)
        identified |= blocked
        missing |= blocked
    return identified, missing
