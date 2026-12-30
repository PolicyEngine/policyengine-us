from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    _spouse_of,
    caregiver_matches,
    children_in_care,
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


def _cents(amount):
    # Only restore a cent amount when it reproduces the stored value.
    # An exact report or a calculated amount can have finer precision.
    scaled = amount * 100
    nearest = np.rint(scaled)
    dollars = nearest / 100
    return where(
        (amount == dollars) | (amount == dollars.astype(np.float32)), nearest, scaled
    )


def annual_family_cents(spm_unit, period, members, sources):
    # Restore cents before summing. A float32 monthly total can put the
    # family on the wrong side of a limit even when each entry is exact.
    person = spm_unit.members
    cents = np.zeros(person.count, dtype=np.float64)
    year = period.this_year
    for source in sources:
        annual, supplied = reported_amount(person, source, year)
        base = PRE_RESPONSE_INPUTS.get(source)
        if base and has_input_for_period(person.simulation, base, year):
            # Keep modeled wage changes when they differ from the original entry.
            original, entered = reported_amount(person, base, year)
            unchanged = original.astype(np.float32) == annual
            annual = where(entered & ~supplied & unchanged, original, annual)
        source_cents = _cents(annual)
        if has_input_for_period(person.simulation, source, period):
            monthly, entered = reported_amount(person, source, period)
            source_cents = where(entered, _cents(monthly) * 12, source_cents)
        cents += source_cents
    return spm_unit.sum(where(members, cents, 0))


def _family_standards(spm_unit, period, parameters, *, include_intact):
    """Return annual income in cents and the applicable guideline in dollars."""
    if not current_family_rules(period):
        return None
    members = family_members(spm_unit, period)
    smaller = spm_unit.any(~members)
    changed = smaller.copy()
    name = "dc_ccsp_countable_income"
    override = has_input_for_period(spm_unit.simulation, name, period)
    if override:
        monthly, supplied = reported_amount(spm_unit, name, period)
        # A different family's override bypasses the formula for omitted rows.
        changed |= ~supplied
    if not include_intact and not changed.any():
        return None
    year = period.this_year
    size = spm_unit.sum(members)
    group = spm_unit.household("state_group_str", year)
    adjusted = fpg(size, group, year, parameters)
    guideline = where(smaller, adjusted, spm_unit("spm_unit_fpg", year))
    if override and supplied.all():
        cents = _cents(monthly) * 12
    else:
        sources = parameters(
            period
        ).gov.states.dc.dhs.ccsp.income.countable_income.sources
        cents = annual_family_cents(spm_unit, period, members, sources)
        if override:
            cents = where(supplied, _cents(monthly) * 12, cents)
    return changed, cents, guideline, size


def adjusted_standards(spm_unit, period, parameters):
    standards = _family_standards(spm_unit, period, parameters, include_intact=False)
    if standards is None:
        return None
    changed, cents, guideline, size = standards
    return changed, cents / 100, guideline, size


def fee_ratio(person, period, parameters):
    unit = person.spm_unit.reference_entity
    standards = _family_standards(unit, period, parameters, include_intact=True)
    if standards is None:
        ratio = unit("dc_ccsp_countable_income", period) / unit("spm_unit_fpg", period)
    else:
        # The published labels are whole percentages of the annual guideline.
        _, cents, guideline, _ = standards
        ratio = (cents // guideline) / 100
    return unit.project(ratio)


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
        cents = annual_family_cents(spm_unit, period, members, sources)
        return where(spm_unit.any(~members), cents / 1200, original)
