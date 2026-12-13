from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    linked_parents,
    tax_unit_parent_paths,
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
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # 13 CSR 40-2.310(9)(A)1 and DSS Manual 0210.015.35.10 exclude all
        # earned income of a dependent child receiving TA who is a full-time
        # student or a part-time student not employed full-time (approximated
        # here by student status). The six-month calendar-year limitation on
        # this exclusion within the 185% gross income test is not modeled;
        # the exclusion is unlimited in the grant computation.
        year = period.this_year
        in_secondary_school = person("is_in_secondary_school", year)
        full_time_student = person("is_full_time_student", year)
        dependent_child = person("mo_tanf_dependent_child", period)
        student_child = dependent_child & (full_time_student | in_secondary_school)
        # DSS Manual 0210.015.35.15 disregards earnings of a full-time
        # secondary student under 19 who cares for their own child.
        age = person("monthly_age", period)
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        teen_student = (age < p.student) & in_secondary_school & full_time_student
        if not np.any(teen_student):
            return student_child
        unknown_child, tax_unit_parent = tax_unit_parent_paths(
            person, period, dependent_child
        )
        presumed_parent = (
            person("is_tax_unit_head_or_spouse", year)
            & ~person("is_tax_unit_dependent", year)
            & unknown_child
        )
        parent = (
            presumed_parent
            | tax_unit_parent
            | linked_parents(person, year, dependent_child, same_spm_unit=True)
        ) & ~person("mo_tanf_is_non_parent_caretaker", year)
        return student_child | (parent & teen_student)
