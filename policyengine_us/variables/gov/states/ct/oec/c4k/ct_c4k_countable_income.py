from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


def counts_earnings(person, period):
    # Per RCSA 17b-749-05(b)(2)(E), "the earnings of a family member
    # who is under the age of eighteen who is not the parent of a
    # child for whom assistance is requested" are excluded from
    # countable income. Parent IDs and own child counts say who the
    # parent is. An own child whom no ID names may be a child in care
    # with a blank parent ID. A tax role stands in on the return that
    # claims the child, or where nobody is known as the parent.
    # `age` is YEAR-defined; use period.this_year to read the annual
    # value rather than age/12 in a monthly formula.
    year = period.this_year
    child = person("ct_c4k_eligible_child", period)
    blank_id = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    is_parent = is_parent_of_child_in_spm_unit(person, year, child) | (
        possible_parent(person, year) & person.spm_unit.any(child & blank_id)
    )
    is_filer = person("is_tax_unit_head_or_spouse", year) & (
        person.tax_unit.any(child) | ~person.spm_unit.any(is_parent)
    )
    is_adult = person("age", year) >= 18
    return person("ct_c4k_member", period) & (is_adult | is_parent | is_filer)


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
