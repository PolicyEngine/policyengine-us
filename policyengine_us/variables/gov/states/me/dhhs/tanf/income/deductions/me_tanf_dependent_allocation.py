from datetime import date

import networkx as nx

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf._maine_tanf_standard import (
    chart_amount,
    chart_child,
)


class me_tanf_dependent_allocation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF dependent allocation after the ordinary earnings disregard"
    unit = USD
    definition_period = MONTH
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf"
    defined_for = StateCode.ME

    def formula_2019_10_01(spm_unit, period, parameters):
        earned = spm_unit.members(
            "me_tanf_earned_income_after_disregard_person", period
        )
        return dependent_allocation(spm_unit, period, parameters, earned)


def dependent_allocation(spm_unit, period, parameters, earned=None):
    """Rule 120A IV B(4)(a). Without earnings, return the unearned portion."""
    person = spm_unit.members
    year = period.this_year
    member = person("me_tanf_is_assistance_unit_member", period)
    supported = (
        ~member
        & ~person("me_tanf_excluded_from_assistance_group", period)
        & (person("receives_ssi", period) | (person("ssi", period) > 0))
    )
    if not np.any(supported):
        return np.zeros(spm_unit.count)

    income = (
        person("me_tanf_gross_unearned_income", period)
        - person("child_support_received", year) / 12
    )
    if earned is not None:
        income = income + earned
    # Rule 118A took effect June 4. Keep earlier monthly periods unchanged.
    if period.start.date >= date(2024, 6, 4):
        return _support_at_home(
            spm_unit, period, parameters(period).gov, member, supported, income
        )

    # Split returns crossing SPM units, and count each dependent just once
    # even when two participating adults are responsible for the child.
    units = spm_unit.members_entity_id
    returns = person.tax_unit.reference_entity.members_entity_id
    _, first, group = np.unique(
        np.stack((units, returns), axis=1),
        axis=0,
        return_index=True,
        return_inverse=True,
    )

    def total(values):
        return np.bincount(group, weights=values)

    gov = parameters(period).gov
    tanf = gov.states.me.dhhs.tanf
    limit = gov.hhs.tanf.cash.eligibility.age_limit
    filer = person("is_tax_unit_head_or_spouse", year)
    adult = member & filer & (person("age", year) >= limit.non_student)
    spouse = (
        supported
        & (person.marital_unit.nb_persons() == 2)
        & person.marital_unit.any(adult)
        & (person.marital_unit.min(group) == person.marital_unit.max(group))
    )
    parents_elsewhere = (
        (person("parent_1_id", year) != 0)
        & (person("parent_2_id", year) != 0)
        & (person("co_resident_parent_1_index", year) < 0)
        & (person("co_resident_parent_2_index", year) < 0)
    )
    child = (
        supported & ~spouse & chart_child(person, period, limit) & ~parents_elsewhere
    )
    has_spouse = total(spouse) > 0
    parent = adult & ~person("is_grandparent_raising_grandchild", year)
    responsible = parent | (adult & has_spouse[group])
    children = total(child) * (total(parent) > 0)
    size = children.astype(int) + has_spouse
    need = chart_amount(tanf, tanf.standard_of_need, size, ~has_spouse)

    # Use the same unearned portion in both comparisons. Only the balance
    # can reduce earnings after the ordinary or Step disregard, before care.
    allocated = min_(need, total(where(responsible, max_(income, 0), 0)))
    return np.bincount(units[first], weights=allocated, minlength=spm_unit.count)


def reported_nonparent(person, year):
    """A missing row and a website zero for everyone supply no evidence."""
    flags = entered_values(person, "is_parent", year)
    counts = entered_values(person, "own_children_in_household", year)
    if flags is None or counts is None:
        return np.zeros(person.count, dtype=bool)
    negative = np.array([flag is not None and not flag for flag in flags])
    zero = np.array([count == 0 for count in counts])
    positive = np.array([bool(flag) for flag in flags])
    return (person("own_children_in_household", year) == 0) & (
        negative | (zero & ~positive & person.household.any(~zero))
    )


def _support_at_home(spm_unit, period, gov, member, supported, income):
    """IV B(4)(a) groups dependents by the adults who owe them support."""
    person = spm_unit.members
    year = period.this_year
    units = spm_unit.members_entity_id
    returns = person.tax_unit.reference_entity.members_entity_id
    couples = person.marital_unit.reference_entity.members_entity_id
    limit = gov.hhs.tanf.cash.eligibility.age_limit
    adult = member & (person("age", year) >= limit.non_student)
    first, second = co_resident_parent_indices(person, year)
    count = person("own_children_in_household", year)
    exhausted = (count > 0) & (linked_child_count(person, year) >= count)
    # Retain the return proxy only when neither a parent nor two absent
    # parents are identified. One absent ID leaves the other slot open.
    unknown = (
        (first < 0)
        & (second < 0)
        & ((person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0))
    )
    proxy = (
        person("is_tax_unit_head_or_spouse", year)
        & ~person("is_grandparent_raising_grandchild", year)
        & ~reported_nonparent(person, year)
        & ~exhausted
    )
    child = chart_child(person, period, limit)
    pair = person.marital_unit.nb_persons() == 2
    spouse = np.zeros(person.count, dtype=bool)
    parents = []
    partners = []
    for row in household_member_indices(person):
        eligible = supported & (row >= 0) & adult[row] & (units[row] == units)
        married = eligible & pair & (couples[row] == couples)
        spouse |= married
        fallback = unknown & proxy[row] & (returns[row] == returns)
        parent = eligible & child & ((first == row) | (second == row) | fallback)
        parents.append(where(parent, row, -1))
        partners.append(where(married, row, -1))

    # Each row is a set of responsible adults. The same set gets one
    # chart lookup for all its supported people, including any spouse.
    rows = np.where(
        spouse[:, None], np.stack(partners, axis=1), np.stack(parents, axis=1)
    )
    rows.sort(axis=1)
    valid = rows[:, -1] >= 0
    if not np.any(valid):
        return np.zeros(spm_unit.count)
    groups, index, size = np.unique(
        rows[valid], axis=0, return_inverse=True, return_counts=True
    )
    child_only = np.bincount(index, weights=spouse[valid]) == 0
    tanf = gov.states.me.dhhs.tanf
    need = chart_amount(tanf, tanf.standard_of_need, size, child_only)
    return _allocate_income(groups, units, need, max_(income, 0), spm_unit.count)


def _allocate_income(groups, units, need, income, count):
    """An adult's available income can meet only one dollar of need per dollar."""
    group_unit = units[groups[:, -1]]
    available = np.where(groups >= 0, income[groups], 0).sum(axis=1)
    result = np.bincount(group_unit, weights=min_(need, available), minlength=count)
    # Only overlapping sets (e.g. a child of one parent and a joint child)
    # need matching. Each source edge caps an adult, each sink edge a need.
    adults, uses = np.unique(groups[groups >= 0], return_counts=True)
    for unit in np.unique(units[adults[uses > 1]]):
        graph = nx.DiGraph()
        for i in np.flatnonzero(group_unit == unit):
            graph.add_edge(("need", i), "sink", capacity=need[i])
            for row in groups[i]:
                if row >= 0:
                    graph.add_edge("source", ("adult", row), capacity=income[row])
                    graph.add_edge(("adult", row), ("need", i), capacity=need[i])
        result[unit] = nx.maximum_flow_value(graph, "source", "sink")
    return result
