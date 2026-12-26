from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def own_parents(person, period):
    """Rows of the parents each person's ids name in their own SPM unit, or -1."""
    unit_id = person.spm_unit.reference_entity.members_entity_id
    return [
        np.where((parent >= 0) & (unit_id[parent] == unit_id), parent, -1)
        for parent in co_resident_parent_indices(person, period.this_year)
    ]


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


def family_ids(person):
    """Number the groups of people who share both a tax unit and an SPM unit."""
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity
    pair = tax_unit.astype(np.int64) * spm_unit.count + spm_unit.members_entity_id
    return np.unique(pair, return_inverse=True)[1]


def lives_with_another(person, selected):
    """Whether someone else in both the tax unit and the SPM unit is selected."""
    family = family_ids(person)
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
