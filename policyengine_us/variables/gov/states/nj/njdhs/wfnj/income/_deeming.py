import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR, max_, min_
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    unlinked_parent,
)

# Ages at which the model takes somebody without entries for a child's parent.
# Not parameterized because this is an imputation rather than a policy rule.
MIN_YEARS_OLDER = 12
MAX_YEARS_OLDER = 50
# Two adults further apart in age may be a parent and a grown child.
MAX_YEARS_BETWEEN_SPOUSES = 15


def yearly(amount, parts_of_a_cent=1):
    """Monthly amounts as 64-bit yearly amounts, rounded to the nearest cent.

    Yearly entries have whole cents, so this takes out what storing a twelfth in
    32 bits added, and sums of these amounts are exact. Earnings after a 75%
    disregard have quarters of a cent: pass 4 for those.
    """
    parts = 100 * parts_of_a_cent
    return np.round(amount.astype(np.float64) * MONTHS_IN_YEAR * parts) / parts


def close_in_age(person, year):
    """Whether the ages in a marital unit are close enough for a couple.

    Without entered marital units, the model pairs the two oldest adults of a tax
    unit, who can be a grandparent and a parent.
    """
    age = person("age", year)
    marital = person.marital_unit
    return marital.max(age) - marital.min(age) <= MAX_YEARS_BETWEEN_SPOUSES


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


def counted_parents(person, year, children, families, on_ssi):
    """SSI recipients and their spouses who count as parents of ``children``.

    Children whom parent ids name are left to those ids. For the others, an
    entry of ``own_children_in_household`` decides. If two people have one and
    the younger may be the other's child, it doesn't settle whose child this is.
    Nor does the entry of somebody more than 50 years older than the child, if
    somebody else in the home can be the parent.

    Many SSI recipients live with children who aren't theirs. So without an
    entry that decides, they count only where nobody else can be the parent:

    - they and their spouse are the only adults in the child's tax unit or SPM
      unit who aren't tax dependents,
    - they are at most 50 years older than the child and at least 12 years
      older than each child without ids in their SPM unit, and
    - nobody else in the home is 12 to 50 years older than the child. An SPM
      unit with children (``families``) of its own is another family, and its
      members don't stand in the way.

    Two people more than 15 years apart in age don't count as spouses here.

    An aunt, or a grandparent in that age range, who raises a child alone looks
    like a parent. ``is_grandparent_raising_grandchild`` or the id of a parent
    who lives elsewhere says that they aren't.
    """
    presumed = presumed_parents(person, year) & ~person(
        "is_grandparent_raising_grandchild", year
    )
    entered = unlinked_parent(person, year) & (
        person("own_children_in_household", year) > 0
    )
    unnamed = children & ~has_parent_ids(person, year)
    age = person("age", year)
    adult = (age >= 18) & ~person("is_tax_unit_dependent", year)

    marital = person.marital_unit
    couple = marital.reference_entity.members_entity_id
    is_couple = close_in_age(person, year)
    home = person.household.reference_entity.members_entity_id
    lives_with_partner = is_couple & (marital.min(home) == marital.max(home))
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    adults_in_couple = np.where(is_couple, marital.sum(adult), adult)
    heads_tax_unit = person.tax_unit.sum(adult) <= adults_in_couple
    heads_spm_unit = person.spm_unit.sum(adult) <= adults_in_couple
    oldest_child = person.spm_unit.max(np.where(unnamed, age, 0))
    old_enough_for_all = age - oldest_child >= MIN_YEARS_OLDER
    has_family = person.spm_unit.any(families)
    ssi_home = person.household.any(on_ssi)

    unsettled = person.filled_array(False)
    by_age = person.filled_array(False)
    for other in household_member_indices(person):
        here = ssi_home & (other >= 0)
        if not here.any():
            continue
        years_older = age - age[other]
        old_enough = years_older >= MIN_YEARS_OLDER
        not_too_old = years_older <= MAX_YEARS_OLDER
        same_spm_unit = spm_unit == spm_unit[other]
        unsettled = unsettled | (
            here
            & old_enough
            & same_spm_unit
            & entered[other]
            & ~(is_couple & (couple == couple[other]))
        )
        possible = here & old_enough & not_too_old & (same_spm_unit | ~has_family)
        in_couple = np.where(lives_with_partner, marital.sum(possible), possible)
        somebody_else = person.household.sum(possible) > in_couple
        # More than 50 years older than the child, beside somebody who can be the
        # parent: the entry can be about a grown child.
        unsettled = unsettled | (
            here
            & same_spm_unit
            & unnamed[other]
            & (years_older > MAX_YEARS_OLDER)
            & somebody_else
        )
        by_age = by_age | (
            here
            & old_enough_for_all
            & old_enough
            & not_too_old
            & unnamed[other]
            & (
                (heads_tax_unit & (tax_unit == tax_unit[other]))
                | (heads_spm_unit & same_spm_unit)
            )
            & ~somebody_else
        )
    decided = entered & ~unsettled & person.spm_unit.any(unnamed)
    return presumed & (decided | by_age)


def deeming_pairs(person, period):
    """Rows of (assistance unit, parent or spouse left out of it), each once.

    A parent whom a child's ids name counts in that child's unit, and a spouse in
    the unit of the member they are married to, even from another SPM unit of
    the household. A child without ids gets the presumed parents in their own
    unit.

    Parents and spouses are left out for their immigration status or because
    they receive SSI. By 10:90-3.12(a), a parent's income counts for children
    under 18, and a spouse's for the other spouse whatever their child's age.

    ``counted_parents`` says which SSI recipients count as parents of children
    without ids. Their income counts for a spouse if either of the two is a
    parent or pregnant, and if the two are at most 15 years apart. Other
    relatives don't belong in a parent's unit (10:90-2.7(a)1ii). The model
    leaves them in, but without this income.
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
    is_parent = counted_parents(person, year, dependent, dependent, on_ssi) | (
        linked_child_count(person, year, dependent) > 0
    )
    parent_or_pregnant = is_parent | person("is_pregnant", period)

    home = person.household.reference_entity.members_entity_id
    lives_with_partner = marital.min(home) == marital.max(home)
    partner_unit = marital.max(np.where(in_unit, unit, -1))
    spouse = (
        (
            ineligible
            | (on_ssi & close_in_age(person, year) & marital.any(parent_or_pregnant))
        )
        & lives_with_partner
        & (partner_unit >= 0)
    )
    pairs.append(np.column_stack((partner_unit[spouse], rows[spouse])))

    own = (
        (ineligible & presumed_parents(person, year))
        | (on_ssi & counted_parents(person, year, minor, dependent, on_ssi))
    ) & person.spm_unit.any(child & without_ids)
    pairs.append(np.column_stack((unit[own], rows[own])))
    return np.unique(np.concatenate(pairs), axis=0).astype(int)


def support_paid(person, period):
    """Child and spousal support that each person pays, as a yearly amount."""
    return yearly(person("child_support_expense", period)) + yearly(
        person("alimony_expense", period)
    )


def after_support_paid(spm_unit, period, income):
    """Yearly income less the support that unit members pay, down to zero.

    A pregnant woman without a child at home isn't eligible for TANF by the state
    plan. The model pays her a grant, so the deduction doesn't add to it. A child
    who is left out for SSI or immigration status is still a child at home.
    """
    person = spm_unit.members
    in_unit = person("nj_wfnj_unit_member", period)
    has_child = spm_unit.any(person("nj_wfnj_dependent_child", period))
    paid = spm_unit.sum(support_paid(person, period) * in_unit) * has_child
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
