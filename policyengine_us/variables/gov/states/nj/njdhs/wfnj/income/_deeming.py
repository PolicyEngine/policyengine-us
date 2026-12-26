import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR, max_, min_
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
    unlinked_parent,
)


def yearly(amount, parts_of_a_cent=1):
    """Monthly amounts as 64-bit yearly amounts, rounded to the nearest cent.

    Yearly entries have whole cents, so this takes out what storing a twelfth in
    32 bits added, and sums of these amounts are exact. Earnings after a 75%
    disregard have quarters of a cent: pass 4 for those.
    """
    parts = 100 * parts_of_a_cent
    return np.round(amount.astype(np.float64) * MONTHS_IN_YEAR * parts) / parts


def presumed_parents(person, year):
    """Adults who count as the parents of the children without ids in their unit.

    Those are the unlinked parents. If there are none, known parents in the unit
    stand in for them, or else its adults who are nobody's tax dependents.
    """
    is_parent = person("is_parent", year)
    unlinked = unlinked_parent(person, year)
    stand_in = (
        (person("age", year) >= 18)
        & ~person("is_tax_unit_dependent", year)
        & ~person.spm_unit.any(unlinked)
        & (is_parent | ~person.spm_unit.any(is_parent))
    )
    return unlinked | stand_in


def deeming_pairs(person, period):
    """Rows of (assistance unit, parent or spouse left out of it), each once.

    A parent whom a child's ids name counts in that child's unit, and a spouse in
    the unit of the member they are married to, even from another SPM unit of
    the household. A child without ids gets the presumed parents in their own
    unit.

    Parents and spouses are left out for their immigration status or because
    they receive SSI. By 10:90-3.12(a), a parent's income counts for children
    under 18, and a spouse's for the other spouse whatever their child's age.

    Many SSI recipients live with children who aren't theirs. So without ids
    they count as parents only where nobody else can be: they and their spouse
    are the only adults in the child's tax unit or SPM unit who aren't tax
    dependents. Their income counts for a spouse if either of the two is a
    parent or pregnant. Other relatives don't belong in a parent's unit
    (10:90-2.7(a)1ii). The model leaves them in, but without this income.
    """
    year = period.this_year
    unit = person.spm_unit.reference_entity.members_entity_id
    rows = np.arange(person.count)
    ineligible = ~person("nj_wfnj_immigration_status_eligible", period)
    in_unit = person("nj_wfnj_unit_member", period)
    on_ssi = ~ineligible & ~in_unit
    dependent = person("nj_wfnj_dependent_child", period)
    child = in_unit & dependent
    minor = child & (person("age_in_month", period) < 18)
    without_ids = ~has_parent_ids(person, year)

    pairs = []
    for parent in co_resident_parent_indices(person, year):
        linked = (parent >= 0) & (
            (child & ineligible[parent]) | (minor & on_ssi[parent])
        )
        pairs.append(np.column_stack((unit[linked], parent[linked])))

    marital = person.marital_unit
    presumed = presumed_parents(person, year)
    adult = (person("age", year) >= 18) & ~person("is_tax_unit_dependent", year)
    may_be_parent = presumed & ~person("is_grandparent_raising_grandchild", year)

    def heads_home_of(children):
        """Whether nobody else can be the parent of children without ids."""
        unnamed = children & without_ids
        heads = person.filled_array(False)
        for group in (person.tax_unit, person.spm_unit):
            only_adults = group.sum(adult) <= marital.sum(adult)
            heads = heads | (group.any(unnamed) & only_adults)
        return may_be_parent & heads

    is_parent = heads_home_of(dependent) | (
        linked_child_count(person, year, dependent) > 0
    )
    parent_or_pregnant = is_parent | person("is_pregnant", period)

    home = person.household.reference_entity.members_entity_id
    lives_with_partner = marital.min(home) == marital.max(home)
    partner_unit = marital.max(np.where(in_unit, unit, -1))
    spouse = (
        (ineligible | (on_ssi & marital.any(parent_or_pregnant)))
        & lives_with_partner
        & (partner_unit >= 0)
    )
    pairs.append(np.column_stack((partner_unit[spouse], rows[spouse])))

    own = (
        (ineligible & presumed) | (on_ssi & heads_home_of(minor))
    ) & person.spm_unit.any(child & without_ids)
    pairs.append(np.column_stack((unit[own], rows[own])))
    return np.unique(np.concatenate(pairs), axis=0).astype(int)


def support_paid(person, period):
    """Child and spousal support that each person pays, as a yearly amount."""
    return yearly(person("child_support_expense", period)) + yearly(
        person("alimony_expense", period)
    )


def after_support_paid(spm_unit, period, income):
    """Yearly income less the support that unit members pay, down to zero."""
    person = spm_unit.members
    in_unit = person("nj_wfnj_unit_member", period)
    paid = spm_unit.sum(support_paid(person, period) * in_unit)
    return income - min_(paid, max_(income, 0))


def deemed_income(spm_unit, period, earned):
    """Yearly income of parents and spouses left out, by assistance unit.

    ``earned`` holds each person's yearly earnings as the test counts them. Their
    unearned income is added and the support they pay is taken off.
    """
    person = spm_unit.members
    unearned = yearly(person("nj_wfnj_unearned_income", period))
    net = earned + unearned - support_paid(person, period)
    return max_(sum_by_unit(spm_unit, deeming_pairs(person, period), net), 0)


def sum_by_unit(spm_unit, pairs, amount):
    return np.bincount(
        pairs[:, 0], weights=amount[pairs[:, 1]], minlength=spm_unit.count
    )
