from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def _second_parent_elsewhere(person, period, ineligible_parent):
    """Row of the other parent of each parent's SSI children, or -1.

    20 CFR 416.1160(d) and 416.1165 count both parents who live with the
    child and don't ask whether they are married. Unmarried parents file
    two returns, so one of them is missing from the child's tax unit. Both
    parent ids of the child must name people in the home. Every blind or
    disabled child on the two returns must name the same two parents;
    otherwise nobody is paired. Nor is a parent on public income
    maintenance, whose income and allowance 416.1161(a)(2) and 416.1165(d)
    leave out. Nor are two spouses recorded as living apart all year, since
    only one of them lives with the child. The year has one answer.
    """
    year = period.this_year
    nobody = np.full(person.count, -1)
    first, second = co_resident_parent_indices(person, year)
    child = person("is_child", year) & person("is_ssi_aged_blind_disabled", year)
    names_both = child & (first >= 0) & (second >= 0)
    if not np.any(names_both):
        return nobody

    parents = np.concatenate((first[names_both], second[names_both]))
    others = np.concatenate((second[names_both], first[names_both]))
    lowest = np.full(person.count, person.count)
    highest = np.full(person.count, -1)
    np.minimum.at(lowest, parents, others)
    np.maximum.at(highest, parents, others)
    other = where(lowest == highest, highest, -1)
    safe = np.maximum(other, 0)

    # A parent in jail for a month doesn't live with the child then. Read the
    # entered residence too: if another home enters the calculated exclusion,
    # Core stores false for this one.
    barred = person.filled_array(False)
    for month in year.get_subperiods(MONTH):
        barred = (
            barred
            | person("ssi_public_institution_exclusion_applies", month)
            | person("ssi_in_public_institution_full_month", month)
        )
    names_pair = names_both & (other[first] == second) & (other[second] == first)
    # The lower of the two parents' rows stands for the pair.
    pair = where(names_pair, np.minimum(first, second), -1)
    own_pair = np.minimum(np.arange(person.count), safe)
    tax_unit = person.tax_unit
    fits = (
        ineligible_parent
        & ~barred
        & ~person("ssi_receives_public_income_maintenance", year)
        & (person("ssi_co_resident_spouse_index", year) < 0)
        & (tax_unit.sum(ineligible_parent) == 1)
        & (tax_unit.min(where(child, pair, person.count)) >= own_pair)
        & (tax_unit.max(where(child, pair, -1)) <= own_pair)
    )
    unit = tax_unit.reference_entity.members_entity_id
    # Such spouses share one household in the input.
    marital_unit = person.marital_unit
    couple = marital_unit.reference_entity.members_entity_id
    apart = (couple[safe] == couple) & marital_unit("marital_unit_lived_apart", year)
    paired = (
        (other >= 0)
        & fits
        & fits[safe]
        & (other[safe] == np.arange(person.count))
        & (unit[safe] != unit)
        & ~apart
    )
    return where(paired, other, -1)


def _spouse_filing_elsewhere(person, period, ineligible_parent):
    """Each person's spouse row, and whether it is a deeming spouse in another unit.

    20 CFR 416.1160(d): a parent's spouse who lives with the child is an
    ineligible parent too. When that spouse files in another tax unit, their
    income still joins the parent's (416.1165), as the couple rate in
    ssi_ineligible_parent_allocation assumes. A second parent on another
    return counts too when the parents are unmarried.
    """
    spouse = _ssi_spouse_index(person, period)
    second_parent = _second_parent_elsewhere(person, period, ineligible_parent)
    spouse = where(second_parent >= 0, second_parent, spouse)
    safe_spouse = np.maximum(spouse, 0)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    elsewhere = (
        ineligible_parent
        & (spouse >= 0)
        & ineligible_parent[safe_spouse]
        & (tax_unit[safe_spouse] != tax_unit)
    )
    return safe_spouse, elsewhere


def _deeming_ended(person, period, elsewhere):
    """Children of a pool from two returns who turned 18 in an earlier month.

    20 CFR 416.1165(g)(7): "In the month following the month in which you
    attain age 18 and thereafter, we do not deem your ineligible parent's
    income to you". So neither parent's income counts from then on. A child
    without monthly ages keeps the yearly age, and so does a child whose
    parents' income comes from one return.
    """
    child = person.tax_unit.any(elsewhere) & person("is_child", period.this_year)
    if not np.any(child):
        return child
    adult = person.filled_array(False)
    month = period.last_month
    while month.start.year == period.start.year:
        adult = adult | (each_age_in_month(person, month) >= 18)
        month = month.last_month
    return child & adult


def _with_spouse_unit(person, safe_spouse, elsewhere, unit_values):
    """A tax unit's values plus those of the unit a deeming spouse files in.

    When spouses in two tax units pool their income, each unit deems the whole
    pool, so its eligible children and its ineligible children's allocations
    must include the other unit's: 416.1165(e)(2) divides "the parental income
    to be deemed equally among those eligible children", and 416.1165(b)
    allocates for "each ineligible child in the household". If only one
    spouse's income counts on both returns, the children of both share it too.
    """
    mutual = safe_spouse[safe_spouse] == np.arange(person.count)
    elsewhere = elsewhere | (mutual & elsewhere[safe_spouse])
    return unit_values + person.tax_unit.sum(
        where(elsewhere, unit_values[safe_spouse], 0)
    )
