from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def fanf_amount(values):
    # Recover cent amounts before aggregating float32 person inputs. Only
    # use cents if they reproduce the stored value exactly, so monthly
    # shares of annual earnings can retain genuine fractions of a cent.
    wide = values.astype(np.float64)
    cents = np.round(wide, 2)
    return where(cents.astype(values.dtype) == values, cents, wide)


def fanf_outside_case(person, period, ssi_counts=None):
    from policyengine_us.variables.household.demographic.person._parent_links import (
        linked_child_count,
    )

    # RSA 167:79 II and He-W 652.03(a). Require a common named adult
    # parent and a positive relationship to every dependent child.
    year = period.this_year
    home = person.spm_unit
    first, second = co_resident_parent_indices(person, year)
    if not np.any((first >= 0) | (second >= 0)):
        return np.zeros(person.count, dtype=bool)

    index = np.arange(person.count)
    child = person("nh_fanf_dependent_child", period)
    adult = person("is_adult", year)
    parent = np.zeros(person.count, dtype=bool)
    common = home.any(child)
    for member in group_member_indices(home):
        dependent = (member >= 0) & child[member]
        named = (first[member] == index) | (second[member] == index)
        parent |= dependent & named
        common &= ~dependent | named

    # A missing second parent ID says nothing about membership.
    relative = np.zeros(person.count, dtype=bool)
    grandparents = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(home):
        resident = (member >= 0) & common[member] & adult[member]
        grandparent = (first[member] == index) | (second[member] == index)
        sibling = (first == member) | (second == member)
        relative |= resident & (grandparent | sibling)
        grandparents |= resident & grandparent

    if not np.any(relative):
        return relative

    # Preserve other possible cases and unresolved parental deeming,
    # even after a minor parent turns 18 during the year.
    uncertain = person("is_pregnant", year) | (~adult & ~child) | (parent & ~common)
    for month in year.get_subperiods(MONTH):
        uncertain |= ~child & (person("age_in_month", month) < 18)
    if ssi_counts is None:
        ssi_counts = person("nh_fanf_ssi_counts", period)
    included = child | parent | ssi_counts
    marriage = person.marital_unit
    unit = home.reference_entity.members_entity_id
    couple = (
        (marriage.nb_persons() == 2)
        & ~marriage("is_couple_inferred_from_ages", year)
        & (marriage.min(unit) == marriage.max(unit))
    )
    # Either grandparent may report the same grown child even if only
    # one parent ID was entered. Keep the couple together in either case.
    linked = linked_child_count(person, year)
    own = person("own_children_in_household", year)
    if period.start >= (2017, 7, 1):
        # An adult sibling of the common parent names the same grandparent.
        shares_parent = (first >= 0) & grandparents[first] & (unit == unit[first])
        shares_parent |= (second >= 0) & grandparents[second] & (unit == unit[second])
        relative |= adult & ~parent & shares_parent & (own <= linked)
    single = (marriage.nb_persons() == 1) & relative & ~included & (own <= linked)
    pair = (
        couple
        & marriage.any(relative)
        & ~marriage.any(~adult | included | uncertain | (own > marriage.max(linked)))
    )
    outside = single | pair
    return outside & ~home.any(uncertain | ~(included | outside))


def fanf_income_sum(spm_unit, period, name):
    person = spm_unit.members
    values = fanf_amount(person(name, period))
    if period.start >= (2017, 7, 1):
        values = where(fanf_outside_case(person, period), 0, values)
    return spm_unit.sum(values)


def fanf_total_income(spm_unit, period, earned):
    unearned = fanf_income_sum(spm_unit, period, "nh_fanf_gross_unearned_income")
    # He-W 654.02(b)(5)-(6) and 654.20(b): subtract court-ordered support
    # actually paid from combined income. Preserve monthly shares of annual amounts.
    year = period.this_year
    person = spm_unit.members
    child_support = fanf_amount(person("child_support_expense", year))
    alimony = fanf_amount(person("alimony_expense", year))
    # He-W 654.20(b)-(e), effective February 24, 2016. A payer with
    # no earnings can still deduct support from combined case income.
    if period.start >= (2016, 2, 24):
        outside = fanf_outside_case(person, period)
        if period.start < (2017, 7, 1):
            outside &= (person("nh_fanf_gross_earned_income", period) == 0) & (
                person("nh_fanf_gross_unearned_income", period) == 0
            )
        child_support = where(outside, 0, child_support)
        alimony = where(outside, 0, alimony)
    support_paid = (
        spm_unit.sum(child_support) + spm_unit.sum(alimony)
    ) / MONTHS_IN_YEAR
    # Remove double-precision residue from the disregard and deductions
    # well below the precision of the float32 monthly sources. Supplied
    # countable totals bypass this calculation and retain their full value.
    return max_(np.round(earned + unearned - support_paid, 10), 0)


class nh_fanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire FANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
        "https://www.dhhs.nh.gov/sr_htm/html/sr_97-03_dated_02_97.htm",
        "https://www.dhhs.nh.gov/fam_htm/newfam.htm",
    )
    defined_for = StateCode.NH

    # Preserve fractions through the strict income test and grant floor.
    dtype = np.float64

    def formula(spm_unit, period, parameters):
        earned = spm_unit("nh_fanf_countable_earned_income", period)
        return fanf_total_income(spm_unit, period, earned)
