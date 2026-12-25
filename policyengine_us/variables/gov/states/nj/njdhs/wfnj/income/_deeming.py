import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def deemed_income(spm_unit, period, earned):
    """Income of immigration-ineligible parents and spouses, by assistance unit.

    ``earned`` holds each person's earnings as the test counts them. Their
    unearned income is added and the support they pay is taken off. A parent
    whom a child's ids name is counted in that child's unit, even when the
    parent lives in another SPM unit of the household. A spouse, or a parent whom
    no id names, is counted in their own unit.
    """
    person = spm_unit.members
    year = period.this_year
    deeming = person("nj_wfnj_deeming_parent", period)
    support = person("child_support_expense", period) + person(
        "alimony_expense", period
    )
    net = (earned + person("nj_wfnj_unearned_income", period) - support).astype(
        np.float64
    )

    unit = person.spm_unit.reference_entity.members_entity_id
    in_unit = person("nj_wfnj_unit_member", period)
    child = in_unit & (person("age", year) < 18)
    rows = np.arange(person.count)
    pairs = []
    named = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, year):
        linked = child & (parent >= 0) & deeming[parent]
        pairs.append(np.column_stack((unit[linked], parent[linked])))
        named[parent[linked]] = True
    own = deeming & (~named | person.marital_unit.any(in_unit))
    pairs.append(np.column_stack((unit[own], rows[own])))
    pairs = np.unique(np.concatenate(pairs), axis=0)
    total = np.bincount(pairs[:, 0], weights=net[pairs[:, 1]], minlength=spm_unit.count)
    return np.maximum(total, 0)
