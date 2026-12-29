"""Identify Vermont caretakers separately for each resident child."""

import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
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
    return identified, missing | guardian_missing
