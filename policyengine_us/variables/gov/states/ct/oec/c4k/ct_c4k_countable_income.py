from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


def child_in_care(person, period):
    # In a year without the state, dependents stand in for eligible children.
    child = person("ct_c4k_child_in_care", period)
    dependent = person("is_tax_unit_dependent", period.this_year)
    return where(person.spm_unit.any(child), child, dependent)


def shares_parent(person, year, child):
    named = linked_child_count(person, year, child) > 0
    units = person.spm_unit.reference_entity.members_entity_id
    sibling = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, year):
        sibling |= (parent >= 0) & named[parent] & (units[parent] == units)
    return sibling


def is_adult_or_known_parent(person, period):
    # A parent under 18 is known if a child in care names them or is on their
    # return, or if they enter an own child and the child in care names nobody.
    # `age` is YEAR-defined; use period.this_year to read the annual
    # value rather than age/12 in a monthly formula.
    year = period.this_year
    child = child_in_care(person, period)
    is_filer = person("is_tax_unit_head_or_spouse", year)
    # A sibling on another return does not rule out the filer's own baby.
    unnamed = person.tax_unit.any(child & ~has_parent_ids(person, year))
    is_parent = is_parent_of_child_in_spm_unit(person, year, child) | (
        is_filer
        & person.tax_unit.any(child)
        & (unnamed | ~shares_parent(person, year, child))
    )
    is_adult = person("age", year) >= 18
    return person("ct_c4k_member", period) & (is_adult | is_parent)


def counts_earnings(person, period):
    # Per RCSA 17b-749-05(b)(2)(E), "the earnings of a family member
    # who is under the age of eighteen who is not the parent of a
    # child for whom assistance is requested" are excluded from
    # countable income. A tax-unit head or spouse under 18 may be the
    # parent even if no entry says so, unless they name the same parent
    # as a child in care.
    year = period.this_year
    sibling = shares_parent(person, year, child_in_care(person, period))
    is_filer = person("is_tax_unit_head_or_spouse", year) & ~sibling
    return is_adult_or_known_parent(person, period) | (
        person("ct_c4k_member", period) & is_filer
    )


def countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.ct.oec.c4k.income
    person = spm_unit.members
    earned_per_person = add(person, period, p.earned_sources)
    earned_income = spm_unit.sum(earned_per_person * counts_earnings(person, period))
    # Unearned income is summed across all members per
    # 17b-749-05(b)(1)(A) ("unearned income of all adult and child
    # family members").
    member = person("ct_c4k_member", period)
    unearned_income = spm_unit.sum(member * add(person, period, p.unearned_sources))
    deductions = spm_unit.sum(member * add(person, period, p.deductions))
    return max_(earned_income + unearned_income - deductions, 0)


class ct_c4k_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Connecticut Care 4 Kids countable income"
    reference = "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-05/"

    def formula(spm_unit, period, parameters):
        return countable_income(spm_unit, period, parameters)
