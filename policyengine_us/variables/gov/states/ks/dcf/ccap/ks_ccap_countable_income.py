from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class ks_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kansas CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm6200.htm",  # Unearned income
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm6300.htm",  # Earned income
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm6410.htm",  # Income exemptions
    )

    def formula(spm_unit, period, parameters):
        # KEESM 6410 (Children's Earnings): "the earnings of any child under age
        # 18 (or age 19 if the child is working toward the attainment of a high
        # school diploma or its equivalent) are exempt unless the child is
        # legally responsible for another person in the nuclear family." Count
        # earned income for members aged 18+, except a dependent of 18 who still
        # attends high school, and for any minor who is a parent
        # (is_parent, i.e. has their own child in the household — legally
        # responsible for another nuclear-family member), so a teen parent's own
        # wages stay countable. Count unearned income at any age on the case.
        p = parameters(period).gov.states.ks.dcf.ccap.income.countable_income
        person = spm_unit.members
        year = period.this_year
        age = each_age_in_month(person, period)
        pupil = person("is_in_secondary_school", year) | person(
            "is_in_k12_school", year
        )
        dependent = person("is_tax_unit_dependent", year) | person(
            "claimed_as_dependent_on_another_return", year
        )
        exempt_at_18 = pupil & dependent & (age < 19)
        is_adult = (age >= 18) & ~exempt_at_18
        # An is_parent input in another family can suppress its formula.
        # Keep both sources of evidence for a pupil's own children.
        is_minor_parent = (
            person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        earnings_counted = is_adult | is_minor_parent
        earned_per_person = add(person, period, p.earned)
        if (period.start.year, period.start.month) >= (2021, 7):
            # KEESM 6300 counts the profit of every kind of business. It
            # doesn't say that a loss lowers other income, so a loss in
            # this entry counts as zero.
            practice = max_(person("sstb_self_employment_income", period), 0)
            earned_per_person = earned_per_person + practice
        outside = person("ks_ccap_is_outside_case", period)
        earned_income = spm_unit.sum(earned_per_person * earnings_counted * ~outside)
        # Preserve the original source-by-source rounding for intact units.
        unearned_income = add(spm_unit, period, p.unearned)
        if np.any(outside):
            included = spm_unit.sum(add(person, period, p.unearned) * ~outside)
            unearned_income = where(spm_unit.any(outside), included, unearned_income)
        child_support = person("ks_ccap_countable_child_support", period)
        return (
            earned_income
            + unearned_income
            + spm_unit.sum(max_(child_support, 0) * ~outside)
        )
