from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._maine_tanf_standard import (
    chart_amount,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_support_ties_known import (
    dependent_children,
    support_rows,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    returns_with_shared_needs,
    support_groups,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
)


def support_paid(person, period, parameters, *, withheld=False):
    """Separate Rule 126A garnishment from the Rule 120A IV B(4)(b) balance."""
    if period.start.date < date(2025, 11, 30):
        return np.zeros(person.count)
    paid = person("child_support_expense", period.this_year).astype(float)
    if not np.any(paid > 0):
        return np.zeros(person.count)
    limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
    adult = person("age_in_month", period) >= limit.non_student
    wages = person("employment_income_before_lsr", period.this_year).astype(float)
    paid_cents = np.rint(max_(paid, 0) * 100)
    # Rule 126A III B. Compensation is already net of this month's withholding.
    name = "me_tanf_workers_compensation_withholding"
    if has_input_for_period(person.simulation, name, period):
        compensation_withheld = max_(person(name, period).astype(float), 0)
        paid_cents = max_(paid_cents - np.rint(compensation_withheld * 1_200), 0)
    withheld_cents = min_(paid_cents, np.rint(max_(wages, 0) * 100))
    amount = withheld_cents if withheld else paid_cents - withheld_cents
    return where(adult & counts_income(person, period), amount / 1_200, 0)


def ordinary_earnings(person, period, parameters):
    earned = person("me_tanf_earned_income_after_disregard_person", period)
    withheld = support_paid(person, period, parameters, withheld=True)
    if not np.any(withheld):
        return earned
    # Keep the existing student exclusion. For wages alone, start with the
    # stored annual cents rather than a rounded monthly earnings amount.
    p = parameters(period).gov.states.me.dhhs.tanf.earned_income
    wages = person("employment_income_before_lsr", period.this_year).astype(float)
    net_wages = (np.rint(wages * 100) - np.rint(withheld * 1_200)) / 1_200
    wages_only = person("me_tanf_gross_earned_income", period) == person(
        "employment_income_before_lsr", period
    )
    rate = 1 - p.percentage_disregard
    # Match the wage exclusion in me_tanf_earned_income_after_disregard_person.
    # Withholding from excluded wages cannot reduce self-employment income.
    year = period.this_year
    exclusion = p.student_wage_exclusion
    full_time = person("me_tanf_is_full_time_student", year) & ~person(
        "me_tanf_part_time_secondary_student", period
    )
    part_time = person("is_in_secondary_school", year) | person(
        "is_part_time_college_student", year
    )
    below_limit = (
        person("weekly_hours_worked_before_lsr", year) < exclusion.full_time_work_hours
    )
    excluded = (
        exclusion.in_effect
        & person("me_tanf_is_child_in_assistance_unit", period)
        & (full_time | (part_time & below_limit))
    )
    # With mixed earnings the same deduction reduces the counted amount
    # by the counted share of the garnishment.
    return where(
        wages_only & (withheld > 0) & (earned > 0),
        max_(net_wages - p.flat_deduction, 0) * rate,
        max_(earned.astype(float) - where(excluded, 0, withheld) * rate, 0),
    )


class me_tanf_dependent_allocation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF dependent allocation after the ordinary earnings disregard"
    documentation = (
        "An adult in the grant may reserve their own income for a spouse or "
        "child in the home who gets SSI or is left out for immigration "
        "status. Use the regular need if a spouse is supported "
        "and the child-only need otherwise. A unit income total alone identifies "
        "no responsible adult."
    )
    unit = USD
    definition_period = MONTH
    # Rule 120A, Chapter IV B(4)(a) and E(5).
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=4"
    defined_for = StateCode.ME

    def formula_2019_10_01(spm_unit, period, parameters):
        earned = ordinary_earnings(spm_unit.members, period, parameters)
        return dependent_allocation(spm_unit, period, parameters, earned)


def dependent_allocation(spm_unit, period, parameters, earned=None):
    """Without earnings, return just the allocation against unearned income."""
    person = spm_unit.members
    member = person("me_tanf_is_assistance_unit_member", period)
    if np.all(member):
        return np.zeros(spm_unit.count)
    # Only the SSI and immigration exclusions support an allocation under
    # this rule. An entered exclusion doesn't.
    excluded_status = ~person("me_tanf_immigration_eligible_person", period)
    supported = (
        ~member
        & ~person("me_tanf_excluded_from_assistance_group", period)
        & (
            excluded_status
            | person("receives_ssi", period)
            | (person("ssi", period) > 0)
        )
    )
    if not np.any(supported):
        return np.zeros(spm_unit.count)

    # Split returns across homes before matching adults to dependents.
    units = spm_unit.members_entity_id
    returns = returns_with_shared_needs(person, period, units, member, supported)
    _, first, group = np.unique(
        np.stack((units, returns), axis=1),
        axis=0,
        return_index=True,
        return_inverse=True,
    )
    tanf = parameters(period).gov.states.me.dhhs.tanf
    adult = person("age_in_month", period) >= tanf.dependent_child_age_limit.non_student
    # July is the first full month after Rule 118A took effect June 4. Before it,
    # a spouse on SSI keeps the need on their own return.
    current = period.start.date >= date(2024, 6, 4)
    responsible, children, spouse, own_children, married, own_only = support_groups(
        person, period, group, member, supported, adult, excluded_status | current
    )
    need = chart_amount(tanf, tanf.standard_of_need, children + spouse, ~spouse)

    # Floor losses before adding earnings. Apply only the unused balance to
    # ordinary or Step earnings, before subtracting household care costs.
    income = person("me_tanf_unearned_income_person", period).astype(float)
    if earned is not None:
        income = income + earned
    # Income already reserved for support cannot fund a second allocation.
    income = max_(income - support_paid(person, period, parameters), 0)
    # IV B(4)(a). Beside a supported spouse, each parent of a shared child
    # covers only their own spouse and children. IV E(5) limits two parents on
    # separate returns likewise if only one of them has the second child.
    size = own_children + married
    own_need = chart_amount(tanf, tanf.standard_of_need, size, ~married)
    covered = where(own_only[group], min_(income, own_need), income)
    available = np.bincount(group, weights=where(responsible, covered, 0))
    own = np.bincount(group, weights=where(married, covered, 0))
    child_need = chart_amount(tanf, tanf.standard_of_need, children, True)
    need = min_(need, child_need + own)
    by_return = np.bincount(
        units[first], weights=min_(need, available), minlength=spm_unit.count
    )
    if not current:
        return by_return
    known = spm_unit("me_tanf_support_ties_known", period.this_year)
    if not np.any(known):
        return by_return
    at_home = _support_at_home(
        spm_unit, period, parameters, member, supported & known[units], income
    )
    return where(known, at_home, by_return)


def _support_at_home(spm_unit, period, parameters, member, supported, income):
    """IV B(4)(a) groups dependents by the adults who owe them support."""
    units = spm_unit.members_entity_id
    gov = parameters(period).gov
    limit = gov.hhs.tanf.cash.eligibility.age_limit
    person = spm_unit.members
    dependent = dependent_children(person, period, limit)
    adult = person("age_in_month", period) >= limit.non_student
    rows, spouse, _ = support_rows(
        spm_unit, period.this_year, adult, member, supported, dependent
    )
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
