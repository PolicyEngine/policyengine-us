from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    _spouse_of,
    caregiver_matches,
    children_in_care,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
)

# A named parent and another adult this many years apart aren't taken for the
# two parents of one child. This is an assumption about missing entries.
CO_PARENT_AGE_GAP = 16


# OSSE manual and sliding fee scale for the plan beginning October 2024.
def current_family_rules(period):
    return period.start >= (2024, 10, 1)


def family_members(spm_unit, period):
    """Manual §2.5.5 includes children at home and their resident parents."""
    person = spm_unit.members
    if not current_family_rules(period):
        return np.ones(person.count, dtype=bool)
    caregiver = person("dc_ccsp_caregiver", period)
    settled, _ = caregiver_matches(person, period, caregiver)
    child = person("is_child", period.this_year) | person(
        "is_tax_unit_dependent", period
    )
    unit = spm_unit.members_entity_id
    parents = caregiver.copy()
    for parent in co_resident_parent_indices(person, period):
        named = child & (parent >= 0) & (unit[parent] == unit)
        parents[parent[named]] = True
    # A count may belong to a child outside care. Do not drop that parent
    # just because only the attending child's caregivers decide activity.
    outside = child & ~children_in_care(person, period)
    has_children = person("own_children_in_household", period.this_year) > 0
    partner = person("is_unmarried_partner_of_household_head", period.this_year)
    parents |= has_children & (partner | person.spm_unit.any(outside))
    members = child | parents | _spouse_of(person, period, parents)
    unnamed = _may_be_the_unnamed_parent(person, period, members)
    return ~settled | person.spm_unit.any(unnamed) | members


def _may_be_the_unnamed_parent(person, period, members):
    """Adults who may be the second parent of a child who names only one.

    The same entries describe a couple with a common child and a parent whose
    partner isn't the other parent. So the whole unit counts until an entry
    tells: the child's second parent ID, also one that names somebody who
    lives elsewhere, or parent IDs that make the two adults parent and child
    or siblings.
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


def annual_family_cents(spm_unit, period, members, sources):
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
    return spm_unit.sum(where(members, cents, 0))


def annual_family_income(spm_unit, period, members, sources):
    return annual_family_cents(spm_unit, period, members, sources) / 100


def family_countable_income(spm_unit, period, parameters):
    """Restore income only for families missing a monthly entry."""
    name = "dc_ccsp_countable_income"
    income = spm_unit(name, period)
    if not has_input_for_period(spm_unit.simulation, name, period):
        return income
    entered = reported(spm_unit, name, period)
    if entered.all():
        return income
    sources = parameters(period).gov.states.dc.dhs.ccsp.income.countable_income.sources
    person = spm_unit.members
    child = children_in_care(person, period)
    filer = person.tax_unit.any(child) & person("is_tax_unit_head_or_spouse", period)
    linked = child | _spouse_of(person, period, filer) | filer
    known = linked.copy()
    for parent in co_resident_parent_indices(person, period):
        known[parent[linked & (parent >= 0)]] = True
        known |= (parent >= 0) & linked[parent]
    # A separately filing adult could be the applicant's grown child or
    # the child's other parent. Keep the original income until IDs settle it.
    unlinked = (
        person.spm_unit.any(child) & ~known & ~person("is_child", period.this_year)
    )
    if unlinked.any():
        entered |= spm_unit.any(unlinked & (add(person, period, sources) != 0))
    return where(entered, income, add(spm_unit, period, sources))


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
    sources = parameters(period).gov.states.dc.dhs.ccsp.income.countable_income.sources
    annual = annual_family_income(spm_unit, period, members, sources)
    name = "dc_ccsp_countable_income"
    if has_input_for_period(spm_unit.simulation, name, period):
        income = spm_unit(name, period)
        entered = np.rint(income.astype(np.float64) * 100) * 12 / 100
        annual = where(reported(spm_unit, name, period), entered, annual)
    return changed, annual, adjusted, size


def fee_ratio(person, period, parameters):
    unit = person.spm_unit.reference_entity
    if not current_family_rules(period):
        income = family_countable_income(unit, period, parameters)
        return unit.project(income / unit("spm_unit_fpg", period))

    year = period.this_year
    members = family_members(unit, period)
    guideline = unit("spm_unit_fpg", year)
    changed = unit.any(~members)
    if changed.any():
        group = unit.household("state_group_str", year)
        adjusted = fpg(unit.sum(members), group, year, parameters)
        guideline = where(changed, adjusted, guideline)

    sources = parameters(period).gov.states.dc.dhs.ccsp.income.countable_income.sources
    cents = annual_family_cents(unit, period, members, sources)
    if has_input_for_period(unit.simulation, "dc_ccsp_countable_income", period):
        monthly = family_countable_income(unit, period, parameters).astype(np.float64)
        # Keep annual precision for restored income, even at a row boundary.
        entered = reported(unit, "dc_ccsp_countable_income", period)
        cents = where(entered | (monthly == 0), np.rint(monthly * 100) * 12, cents)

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
