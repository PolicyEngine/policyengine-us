from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)


# 7 AAC 45.375(b) includes these payments beyond the shared TANF list.
PARENTS_PAYMENTS = [
    "workers_compensation",
    "disability_benefits",
    "military_retirement_income",
    "strike_benefits",
]


def parents_payments(person, period, parameters):
    year = period.this_year
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    pupil = person("is_in_secondary_school", year)
    child = person("age", year) < where(pupil, limit.student, limit.non_student)
    outside = (
        child
        | person("ak_atap_outside_grown_child", period)
        | person("is_grandparent_raising_grandchild", year)
    )
    # Infer a parent from the return only for children without parent IDs.
    unnamed = person.tax_unit.any(child & ~has_parent_ids(person, year))
    # A grandparent's count may refer to a linked grown child.
    grown = linked_child_count(person, year, ~child)
    parent = ~outside & (
        (linked_child_count(person, year, child) > 0)
        | (person("own_children_in_household", year) > grown)
        | (person("is_tax_unit_head_or_spouse", year) & unnamed)
    )
    member = parent | (~outside & person.marital_unit.any(parent))
    # An entered total already covers every source for this person.
    complete = has_entry(person, "tanf_gross_unearned_income", period)
    amount = max_(add(person, period, PARENTS_PAYMENTS), 0)
    return where(member & ~complete, amount, 0)


class ak_atap_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska ATAP countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.470&secEnd=7.45.470",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.400&secEnd=7.45.400",
    )
    defined_for = StateCode.AK

    def formula(spm_unit, period, parameters):
        # Per 7 AAC 45.400, recipients must surrender child support payments
        # to Child Support Services Agency but may retain up to $50 monthly.
        p = parameters(period).gov.states.ak.dpa.atap.income
        person = spm_unit.members
        outside = person("ak_atap_outside_grown_child", period)
        gross_unearned = spm_unit.sum(
            where(outside, 0, person("tanf_gross_unearned_income", period))
        )
        gross_unearned = gross_unearned + spm_unit.sum(
            parents_payments(person, period, parameters)
        )
        child_support = spm_unit.sum(
            where(outside, 0, person("child_support_received", period))
        )
        # Exclude up to $50 of child support (deduction)
        child_support_exclusion = min_(child_support, p.deductions.child_support)
        return gross_unearned - child_support_exclusion
