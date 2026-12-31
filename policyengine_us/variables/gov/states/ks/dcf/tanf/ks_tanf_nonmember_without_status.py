import numpy as np

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_excluded_for_immigration_status import (
    claims_unlinked_child,
    entered_nonparent,
    tanf_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


def relative_of_parent(person, period, linked_parent):
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    grandparent1, grandparent2 = co_resident_parent_indices(person, period)
    rows = np.arange(person.count)
    relative = np.zeros(person.count, dtype=bool)
    for other in group_member_indices(person.spm_unit):
        parent = (other >= 0) & (other != rows) & linked_parent[other]
        grandparent = (grandparent1[other] == rows) | (grandparent2[other] == rows)
        sibling = (
            (first != 0) & ((first == first[other]) | (first == second[other]))
        ) | ((second != 0) & ((second == first[other]) | (second == second[other])))
        relative |= parent & (grandparent | sibling)
    return relative


class ks_tanf_nonmember_without_status(Variable):
    value_type = bool
    entity = Person
    label = "Kansas TANF nonmember without qualifying immigration status whose income is disregarded"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/current/keesm4110.htm#4111",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm4113.htm#4113",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6500.htm#6510",
    )

    def formula_1997(person, period, parameters):
        candidate = ~person("is_citizen_or_legal_immigrant", period) & ~person(
            "ks_tanf_excluded_for_immigration_status", period
        )
        if not candidate.any():
            return candidate

        child = tanf_children(person, period, parameters)
        linked = has_parent_ids(person, period)
        # Somebody who enters a child of their own may be the parent.
        possible = possible_parent(person, period)
        parent = is_parent_of_child_in_spm_unit(person, period, child) | possible
        alone = ~person.spm_unit.any(parent | person("is_pregnant", period))
        caregiver = alone & (
            (person.spm_unit.any(child) & ~person.spm_unit.any(child & ~linked))
            | (
                entered_nonparent(person, period)
                & claims_unlinked_child(person, period, child & ~linked)
            )
        )
        linked_parent = is_parent_of_child_in_spm_unit(person, period, child & linked)
        # A relative with a child of their own may be the parent of a child who
        # names only somebody elsewhere.
        first, second = co_resident_parent_indices(person, period)
        elsewhere = child & linked & (first < 0) & (second < 0)
        own_child = possible & person.spm_unit.any(elsewhere)
        relative = relative_of_parent(person, period, linked_parent) & ~own_child
        known = caregiver | relative
        if not (candidate & ~known).any():
            return candidate

        # A relative and a mandatory partner can look alike. Their treatment
        # agrees only when each source is zero, even before netting losses.
        date = max(str(period.start), "2010-07-01")
        sources = parameters(date).gov.hhs.tanf.cash.income.sources
        empty = np.ones(person.count, dtype=bool)
        for name in (
            *sources.earned,
            *sources.unearned,
            "bank_account_assets",
            "stock_assets",
            "bond_assets",
        ):
            empty &= person(name, period) == 0
        # Income entered by month doesn't reach the yearly sources.
        for month in period.get_subperiods(MONTH):
            for name in ("tanf_gross_earned_income", "tanf_gross_unearned_income"):
                if has_input_for_period(person.simulation, name, month):
                    empty &= person(name, month) == 0
        return candidate & (known | empty)
