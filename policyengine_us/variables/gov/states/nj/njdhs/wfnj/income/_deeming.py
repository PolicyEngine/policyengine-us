import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    unlinked_parent,
)


def deeming_pairs(person, period):
    """Rows of (assistance unit, ineligible parent or spouse), each once.

    A parent whom a child's ids name counts in that child's unit, and a spouse in
    the unit of the member they are married to, even from another SPM unit. A
    child without ids gets the unlinked parents in their own unit. If there are
    none, the unit's adults who are nobody's tax dependents stand in for them.
    """
    year = period.this_year
    unit = person.spm_unit.reference_entity.members_entity_id
    rows = np.arange(person.count)
    ineligible = ~person("nj_wfnj_immigration_status_eligible", period)
    in_unit = person("nj_wfnj_unit_member", period)
    age = person("age", year)
    child = in_unit & (
        (age < 18) | ((age < 19) & person("is_in_secondary_school", year))
    )

    pairs = []
    for parent in co_resident_parent_indices(person, year):
        linked = child & (parent >= 0) & ineligible[parent]
        pairs.append(np.column_stack((unit[linked], parent[linked])))

    partner_unit = person.marital_unit.max(np.where(in_unit, unit, -1))
    spouse = ineligible & (partner_unit >= 0)
    pairs.append(np.column_stack((partner_unit[spouse], rows[spouse])))

    unlinked = unlinked_parent(person, year)
    stand_in = (
        (age >= 18)
        & ~person("is_tax_unit_dependent", year)
        & ~person.spm_unit.any(unlinked)
    )
    own = (
        ineligible
        & (unlinked | stand_in)
        & person.spm_unit.any(child & ~has_parent_ids(person, year))
    )
    pairs.append(np.column_stack((unit[own], rows[own])))
    return np.unique(np.concatenate(pairs), axis=0).astype(int)


def deemed_income(spm_unit, period, earned):
    """Income of ineligible parents and spouses, by assistance unit.

    ``earned`` holds each person's earnings as the test counts them. Their
    unearned income is added and the support they pay is taken off.
    """
    person = spm_unit.members
    support = person("child_support_expense", period) + person(
        "alimony_expense", period
    )
    net = (earned + person("nj_wfnj_unearned_income", period) - support).astype(
        np.float64
    )
    pairs = deeming_pairs(person, period)
    total = np.bincount(pairs[:, 0], weights=net[pairs[:, 1]], minlength=spm_unit.count)
    return np.maximum(total, 0)
