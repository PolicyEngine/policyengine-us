from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    sum_monthly_sources,
    truncate_monthly_amount,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)


SELF_EMPLOYMENT_SOURCES = (
    "self_employment_income_before_lsr",
    "sstb_self_employment_income_before_lsr",
)


def _parents_farm_profit(person, period):
    year = period.this_year
    child = person("ga_tanf_is_child", period)
    adult = ~child & ~person("is_grandparent_raising_grandchild", year)
    # Infer parenthood from filing status only for children without parent IDs.
    unlinked_child = person.tax_unit.any(child & ~has_parent_ids(person, year))
    filer = person("is_tax_unit_head_or_spouse", year)
    # A grandparent's own-child count may refer to the adult parent.
    linked_adults = linked_child_count(person, year, ~child)
    parent = adult & (
        (linked_child_count(person, year, child) > 0)
        | (person("own_children_in_household", year) > linked_adults)
        | (filer & unlinked_child)
    )
    member = parent | (adult & person.marital_unit.any(parent))
    # Chart 1530.1 includes farming. Losses cannot offset other earnings.
    return where(member, max_(person("farm_operations_income", period), 0), 0)


class ga_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF gross earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1530/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1540/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1347/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1610/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash
        is_child = person("ga_tanf_is_child", period)
        # Chart 1530.1 includes part-time students in the wage exclusion.
        is_student = (
            person("is_full_time_student", period.this_year)
            | person("is_in_secondary_school", period.this_year)
            | person("is_part_time_college_student", period.this_year)
        )
        under_student_age = (
            person("age_in_month", period) < p.eligibility.age_limit.student
        )
        student_child = is_child & is_student & under_student_age
        # A supplied monthly total takes the place of its component sources.
        name = "tanf_gross_earned_income"
        supplied = has_entry(person, name, period)
        if supplied.all():
            earned = person(name, period)
        else:
            # Section 1540 combines each person's self-employment income
            # before dropping fractional cents from the monthly amount.
            sources = p.income.sources.earned
            business = [s for s in sources if s in SELF_EMPLOYMENT_SOURCES]
            other = [s for s in sources if s not in SELF_EMPLOYMENT_SOURCES]
            earned = sum_monthly_sources(person, period, other)
            if business or period.start.year >= 2020:
                own_business = add(person, period, business) if business else 0
                if period.start.year >= 2020:
                    own_business = own_business + _parents_farm_profit(person, period)
                earned = earned + truncate_monthly_amount(own_business)
            earned = earned + person("ga_tanf_managed_rental_income", period)
            if supplied.any():
                earned = where(supplied, person(name, period), earned)
        return where(student_child, 0, earned)
