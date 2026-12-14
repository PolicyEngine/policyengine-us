from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    sum_monthly_sources,
    truncate_monthly_amount,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


SELF_EMPLOYMENT_SOURCES = (
    "self_employment_income_before_lsr",
    "sstb_self_employment_income_before_lsr",
)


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
        # Section 1205 includes children with their parents across tax units.
        first, second = co_resident_parent_indices(person, period.this_year)
        unit = person.spm_unit.reference_entity.members_entity_id
        parent_in_unit = ((first >= 0) & (unit[first] == unit)) | (
            (second >= 0) & (unit[second] == unit)
        )
        # Use tax claims as a fallback, except for a parent heading a case
        # with their own child.
        tax_dependent = person("is_tax_unit_dependent", period.this_year) | person(
            "claimed_as_dependent_on_another_return", period.this_year
        )
        is_dependent = parent_in_unit | (
            tax_dependent & ~person("is_parent", period.this_year)
        )
        # Chart 1530.1 includes part-time students in the wage exclusion.
        is_student = (
            person("is_full_time_student", period.this_year)
            | person("is_in_secondary_school", period.this_year)
            | person("is_part_time_college_student", period.this_year)
        )
        under_student_age = (
            person("monthly_age", period) < p.eligibility.age_limit.student
        )
        student_child = is_dependent & is_student & under_student_age
        # A supplied monthly total takes the place of its component sources.
        if has_input_for_period(person.simulation, "tanf_gross_earned_income", period):
            earned = person("tanf_gross_earned_income", period)
        else:
            # Section 1540 combines each person's self-employment income
            # before dropping fractional cents from the monthly amount.
            sources = p.income.sources.earned
            business = [s for s in sources if s in SELF_EMPLOYMENT_SOURCES]
            other = [s for s in sources if s not in SELF_EMPLOYMENT_SOURCES]
            earned = sum_monthly_sources(person, period, other)
            if business:
                earned = earned + truncate_monthly_amount(add(person, period, business))
        return where(student_child, 0, earned)
