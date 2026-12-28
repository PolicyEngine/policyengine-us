from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
    possible_parent,
)


class ma_ccfa_countable_income_person(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts CCFA countable income for a person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=37",
        "https://web.archive.org/web/20231018152139/https://www.mass.gov/doc/interim-income-eligible-child-care-financial-assistance-program-policies-october-1-2023/download#page=12",
        "https://www.mass.gov/doc/eec-policy-advisory-field-operations-2023-4-child-care-financial-assistance/download#page=3",
        "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=13",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.eec.ccfa.income.countable_income
        gross = add(person, period, p.sources.earned + p.sources.unearned)
        is_parent = person("ma_ccfa_is_parent", period.this_year)
        earned = add(person, period, p.sources.earned)
        if p.exclusions.minor_earnings_in_effect:
            minor = person("is_child", period.this_year)
            gross = gross - where(minor, earned, 0)

        lottery = person("ma_ccfa_lottery_income", period)
        # 606 CMR 10.04(2)(a)3 counts the income of "the parents living with
        # the child receiving financial assistance". A child with parent ids
        # belongs to the residents they name. A child without ids belongs to
        # a reported parent on the same tax return, also if an is_parent entry
        # in another household masks the parent's child count.
        # ma_ccfa_is_parent is broader: it also covers parents of other
        # residents and nonparent tax unit heads.
        year = period.this_year
        # Only a child with days in care receives assistance. If no eligible
        # child in the family has days entered, any of them may be in care.
        child = person("ma_ccfa_eligible_child", period)
        in_care = child & (person("childcare_attending_days_per_month", year) > 0)
        child = where(person.spm_unit.any(in_care), in_care, child)
        child_without_ids = child & ~has_parent_ids(person, year)
        is_childs_parent = (linked_child_count(person, year, child) > 0) | (
            possible_parent(person, year) & (person.tax_unit.sum(child_without_ids) > 0)
        )
        parent_lottery = where(is_childs_parent, lottery, 0)
        if p.only_parent_income_in_effect:
            return where(is_parent, gross + parent_lottery, 0)

        # Support paid is deducted from aggregated household income in
        # ma_ccfa_countable_income, without capping it at the payer's income.
        dependent = person("is_tax_unit_dependent", period.this_year)
        dependent_income = where(dependent, max_(gross - earned + lottery, 0), 0)
        # A dependent's own unearned income counts, also if they are a parent.
        parent_income = gross + where(dependent, lottery, parent_lottery)
        return where(is_parent, parent_income, dependent_income)
