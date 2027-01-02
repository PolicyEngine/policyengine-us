from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    _spouse_of,
    caregiver_matches,
    children_in_care,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)

# A named parent and another adult this many years apart aren't taken for the
# two parents of one child. This is an assumption about missing entries.
CO_PARENT_AGE_GAP = 16


# OSSE manual and sliding fee scale for the plan beginning October 2024.
def current_family_rules(period):
    return period.start >= (2024, 10, 1)


def family_members(spm_unit, period, fee_applicant=None):
    """Determine the applicant's family under manual §2.5.5.

    A child whom an ID links to another adult at home and whom no applicant
    claims belongs to that adult's family.
    An adult whose income counts brings their own children at home.
    """
    person = spm_unit.members
    if not current_family_rules(period):
        return np.ones(person.count, dtype=bool)
    year = period.this_year
    caregiver = person("dc_ccsp_caregiver", period)
    selected = caregiver if fee_applicant is None else fee_applicant
    settled, matched = caregiver_matches(person, period, selected)
    dependent = person("is_tax_unit_dependent", period)
    child = person("is_child", year) | dependent
    # The parents of the children in care, and an adult who may be the parent
    # that a child in care leaves blank.
    applicants = selected | _spouse_of(person, period, selected)
    possible = _may_be_the_unnamed_parent(
        person, period, child | applicants | caregiver
    )
    applicants = applicants | possible | _spouse_of(person, period, possible)

    unit = spm_unit.members_entity_id
    links = [
        (parent, child & (parent >= 0) & (unit[parent] == unit))
        for parent in co_resident_parent_indices(person, period)
    ]
    named = np.zeros(person.count, dtype=bool)
    theirs = np.zeros(person.count, dtype=bool)
    for parent, linked in links:
        named = named | linked
        theirs = theirs | (linked & applicants[parent])
    # Section 2.5.5 leaves out children "who are living at the same address but
    # are not dependents of the applicant". A parent ID has to show it.
    filer = person("is_tax_unit_head_or_spouse", period)
    claimed = dependent & person.tax_unit.any(applicants & filer)
    if fee_applicant is None:
        child = child & (applicants | theirs | claimed | ~named)
    else:
        # Manual §2.5.5 counts "Adults in the household who are dependents
        # of the applicant".
        unlinked = ~named & person("is_child", year) & ~children_in_care(person, period)
        joins = unlinked | (dependent & ~person("is_child", year))
        child = child & (theirs | matched | (joins & claimed))

    parents = applicants.copy()
    for parent, linked in links:
        parents[parent[linked & child]] = True
    # A count may belong to a child outside care whom no ID explains. Do not
    # drop that parent just because only the attending child's caregivers
    # decide activity.
    outside = child & ~children_in_care(person, period)
    unexplained = person("own_children_in_household", year) > linked_child_count(
        person, period
    )
    partner = person("is_unmarried_partner_of_household_head", year)
    parents |= unexplained & (partner | person.spm_unit.any(outside))
    # Whoever's income counts brings the own children at home, and those
    # bring their other resident parent.
    while True:
        adults = parents | _spouse_of(person, period, parents)
        added = np.zeros(person.count, dtype=bool)
        for parent, linked in links:
            added |= linked & adults[parent] & ~child
        if fee_applicant is not None:
            added |= joins & person.tax_unit.any(adults & filer) & ~child
        if not added.any():
            return ~settled | child | adults
        child = child | added
        for parent, linked in links:
            parents[parent[linked & added]] = True


def _may_be_the_unnamed_parent(person, period, members):
    """Adults who may be the second parent of a child who names only one.

    The same entries describe a couple with a common child and a parent whose
    partner isn't the other parent. So that adult counts, with spouse and
    children, until an entry tells: the child's second parent ID, also one
    that names somebody who lives elsewhere, or parent IDs that make the
    two adults parent and child or siblings.
    """
    year = period.this_year
    child = children_in_care(person, period)
    first, second = co_resident_parent_indices(person, period)
    first_id = person("parent_1_id", year)
    second_id = person("parent_2_id", year)
    named = np.maximum(first, second)
    one_blank = child & (named >= 0) & ((first_id == 0) | (second_id == 0))
    if not one_blank.any():
        return np.zeros(person.count, dtype=bool)
    age = np.floor(person("age", year))
    unit = person.spm_unit.reference_entity.members_entity_id
    adult = ~members & ~person("is_tax_unit_dependent", period)
    result = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        share_first = (first_id[member] != 0) & (
            (first_id[member] == first_id[named])
            | (first_id[member] == second_id[named])
        )
        share_second = (second_id[member] != 0) & (
            (second_id[member] == first_id[named])
            | (second_id[member] == second_id[named])
        )
        own_parent = (first[named] == member) | (second[named] == member)
        own_child = (first[member] == named) | (second[member] == named)
        related = share_first | share_second | own_parent | own_child
        possible = (
            one_blank
            & (member >= 0)
            & adult[member]
            & (unit[member] == unit)
            & (age[member] - age >= PARENT_AGE_GAP)
            & (np.abs(age[member] - age[named]) < CO_PARENT_AGE_GAP)
            & ~related
        )
        result[member[possible]] = True
    return result


def annual_family_cents(spm_unit, period, members, sources, split=False):
    # Restore cents before summing. A float32 monthly total can put the
    # family on the wrong side of a limit even when each entry is exact.
    person = spm_unit.members
    cents = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        annual = person(source, period.this_year).astype(np.float64)
        amount = np.rint(annual * 100)
        if has_input_for_period(person.simulation, source, period):
            # A monthly array can contain padding for annual entries.
            monthly = person(source, period).astype(np.float64)
            amount = where(monthly != 0, np.rint(monthly * 100) * 12, amount)
        cents += amount
    family = spm_unit.sum(where(members, cents, 0))
    # Compare the supplied months together so a change in pay need not
    # match the annual average in any one month.
    if has_input_for_period(spm_unit.simulation, "dc_ccsp_countable_income", period):
        home = spm_unit.sum(cents)
        entered = np.zeros_like(home, dtype=np.float64)
        months = np.zeros_like(home, dtype=int)
        for month in period.this_year.get_subperiods(MONTH):
            if not has_input_for_period(
                spm_unit.simulation, "dc_ccsp_countable_income", month
            ):
                continue
            value = spm_unit("dc_ccsp_countable_income", month).astype(np.float64)
            present = np.isfinite(value) & ((value != 0) | ~np.signbit(value))
            entered += where(present, np.rint(value * 100), 0)
            months += present
        # Within one cent per month and closer to the home than the family.
        difference = abs(entered * 12 - home * months)
        pooled = (difference <= 12 * months) & (
            difference < abs(entered * 12 - family * months)
        )
        monthly = spm_unit("dc_ccsp_countable_income", period).astype(np.float64)
        # Core pads missing entries with negative zero.
        supplied = np.isfinite(monthly) & ((monthly != 0) | ~np.signbit(monthly))
        outside = spm_unit.any(~members & (cents != 0))
        drop = outside if split else outside & pooled
        return where(supplied & ~drop, np.rint(monthly * 100) * 12, family)
    return family


def annual_family_income(spm_unit, period, members, sources):
    return annual_family_cents(spm_unit, period, members, sources) / 100


def adjusted_standards(spm_unit, period, parameters):
    """Annual amounts for smaller families. Keep the original monthly tests elsewhere."""
    members = family_members(spm_unit, period)
    changed = spm_unit.any(~members)
    if not changed.any():
        return None
    year = period.this_year
    size = spm_unit.sum(members)
    group = spm_unit.household("state_group_str", year)
    adjusted = fpg(size, group, year, parameters)
    # Only smaller families use these standards.
    sources = parameters(period).gov.states.dc.dhs.ccsp.income.countable_income.sources
    annual = annual_family_income(spm_unit, period, members, sources)
    return changed, annual, adjusted, size


def fee_ratio(person, period, parameters, members=None):
    unit = person.spm_unit.reference_entity
    if not current_family_rules(period):
        income = unit("dc_ccsp_countable_income", period)
        return unit.project(income / unit("spm_unit_fpg", period))

    year = period.this_year
    split = members is not None
    if members is None:
        members = family_members(unit, period)
    guideline = unit("spm_unit_fpg", year)
    changed = unit.any(~members)
    if changed.any():
        group = unit.household("state_group_str", year)
        adjusted = fpg(unit.sum(members), group, year, parameters)
        guideline = where(changed, adjusted, guideline)

    sources = parameters(period).gov.states.dc.dhs.ccsp.income.countable_income.sources
    cents = annual_family_cents(unit, period, members, sources, split=split)

    # The scale prints the top income of each row, 150% of the guideline for
    # the last row without a fee. A cent more belongs to the next row, so
    # round the percentage up.
    guideline_cents = np.rint(guideline.astype(np.float64) * 100)
    percent = -np.floor_divide(
        -100 * cents,
        guideline_cents,
        out=np.zeros_like(guideline_cents),
        where=guideline_cents > 0,
    )
    return unit.project(percent / 100)


class dc_ccsp_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Child Care Subsidy Program (CCSP) countable income"
    definition_period = MONTH
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=12"
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        sources = parameters(
            period
        ).gov.states.dc.dhs.ccsp.income.countable_income.sources
        members = family_members(spm_unit, period)
        original = add(spm_unit, period, sources)
        if members.all():
            return original
        annual = annual_family_income(spm_unit, period, members, sources)
        return where(spm_unit.any(~members), annual / 12, original)
