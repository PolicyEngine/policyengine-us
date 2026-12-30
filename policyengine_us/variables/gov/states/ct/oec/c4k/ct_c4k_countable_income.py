from policyengine_us.model_api import *


def counts_earnings(person, period):
    # Per RCSA 17b-749-05(b)(2)(E), "the earnings of a family member
    # who is under the age of eighteen who is not the parent of a
    # child for whom assistance is requested" are excluded from
    # countable income. Sum earned income sources only for members
    # aged 18+ or who are the tax-unit head/spouse (covering the
    # edge case of a teen parent whose earnings remain countable).
    # `age` is YEAR-defined; use period.this_year to read the annual
    # value rather than age/12 in a monthly formula.
    is_adult = person("age", period.this_year) >= 18
    is_parent = person("is_tax_unit_head_or_spouse", period.this_year)
    return person("ct_c4k_member", period) & (is_adult | is_parent)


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
