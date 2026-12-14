from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
        "https://pamms.dhs.ga.gov/dfcs/tanf/1347/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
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
        under_student_age = person("monthly_age", period) < p.student
        student_child = is_dependent & is_student & under_student_age
        wages = person("tanf_gross_earned_income", period)
        # Chart 1530.1 treats compensation during continued employment
        # separately from the student wage exclusion.
        returning = person("ga_tanf_retains_job_and_expects_to_return", period)
        compensation = person("workers_compensation", period)
        return where(student_child, 0, wages) + where(returning, compensation, 0)
