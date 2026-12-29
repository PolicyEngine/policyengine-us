from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_support_ties_known import (
    support_rows,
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
    by_return = np.bincount(units[first], weights=allocated, minlength=spm_unit.count)
    # July is the first full month after Rule 118A took effect June 4.
    if period.start.date < date(2024, 6, 4):
        return by_return
    known = spm_unit("me_tanf_support_ties_known", year)
    if not np.any(known):
        return by_return
    at_home = _support_at_home(
        spm_unit, period, gov, member, supported & known[units], income
    )
    return where(known, at_home, by_return)


def _support_at_home(spm_unit, period, gov, member, supported, income):
    """IV B(4)(a) groups dependents by the adults who owe them support."""
    units = spm_unit.members_entity_id
    limit = gov.hhs.tanf.cash.eligibility.age_limit
    rows, spouse, _ = support_rows(spm_unit, period.this_year, limit, member, supported)
    valid = rows[:, -1] >= 0
    if not np.any(valid):
        return np.zeros(spm_unit.count)
    groups, index, size = np.unique(
        rows[valid], axis=0, return_inverse=True, return_counts=True
    )
    child_only = np.bincount(index, weights=spouse[valid]) == 0
    tanf = gov.states.me.dhhs.tanf
    need = chart_amount(tanf, tanf.standard_of_need, size, child_only)
    group_unit = units[groups[:, -1]]
    available = np.where(groups >= 0, max_(income[groups], 0), 0).sum(axis=1)
    return np.bincount(
        group_unit, weights=min_(need, available), minlength=spm_unit.count
    )
