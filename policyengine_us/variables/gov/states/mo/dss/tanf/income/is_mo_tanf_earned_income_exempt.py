from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    non_parent_caretaker,
    parents_of,
    tax_unit_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class is_mo_tanf_earned_income_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Person whose earned income is exempt for Missouri TANF"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-310",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-35-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-35-15/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-22/",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # 13 CSR 40-2.310(9)(A)1 and DSS Manual 0210.015.35.10 exclude all
        # earned income of a dependent child receiving TA who is a full-time
        # student or a part-time student not employed full-time. Attendance
        # counts as full time unless an input says otherwise. The six-month
        # calendar-year limitation on this exclusion within the 185% gross
        # income test is not modeled; the exclusion is unlimited in the grant
        # computation.
        in_secondary_school = person("is_in_secondary_school", period.this_year)
        student = person("is_full_time_student", period.this_year) | in_secondary_school
        dependent_child = person("mo_tanf_dependent_child", period)
        part_time = person(
            "mo_tanf_attends_secondary_school_part_time", period.this_year
        )
        works_full_time = person(
            "mo_tanf_part_time_student_works_full_time", period.this_year
        )
        student_child = dependent_child & student & ~(part_time & works_full_time)
        # DSS Manual 0210.015.35.15 also excludes the earnings of a parent
        # under age 19 who is a full-time student in a secondary school or an
        # equivalent level of vocational or technical training.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        # The exemption is for a parent; a non-parent caretaker relative or
        # legal guardian does not qualify. A parent claimed as someone else's
        # tax dependent needs no separate test: under 19 and in secondary
        # school, they are a dependent child, exempt above.
        non_parent = non_parent_caretaker(person, period, dependent_child)
        # A child's parent ids say who the parents are, also on a separate
        # return. The shared return stands in only for a child without ids,
        # so a stepparent of a child with ids is not a parent here. As in
        # mo_tanf_is_assistance_unit_member, the parent flag also marks a
        # parent whom the ids miss, and an explicit false rules a named one out.
        unknown_child = dependent_child & ~has_parent_ids(person, period.this_year)
        presumed_parent = (
            head_or_spouse & ~is_dependent & person.tax_unit.any(unknown_child)
        )
        flagged_parent = tax_unit_parent(
            person, period, dependent_child, dependent_child
        ) & person.tax_unit.any(dependent_child)
        spm_id = person.spm_unit.reference_entity.members_entity_id
        linked_parent = parents_of(person, period, dependent_child, spm_id) & person(
            "mo_tanf_is_parent_of_dependent_child", period.this_year
        )
        parent = (presumed_parent | flagged_parent | linked_parent) & ~non_parent
        age = person("age_in_month", period)
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        teen_parent_student = (
            parent & (age < p.student) & in_secondary_school & ~part_time
        )
        # RSMo 208.026(7) disregards all of a new spouse's income for six
        # months.
        new_spouse = person("mo_tanf_new_spouse_income_and_assets_disregarded", period)
        return student_child | teen_parent_student | new_spouse
