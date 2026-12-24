from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    established_parent_indices,
)


class mo_tanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF dependent child"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-325",
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.040",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-015-00/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # Per 13 CSR 40-2.325(1)(A) and RSMo 208.040.1(1), a dependent child
        # is under age 18, or under age 19 and a full-time student in a
        # secondary school (or an equivalent level of vocational or technical
        # training) who is expected to finish before age 19. The age limits
        # match the federal minor-child definition in 45 CFR 260.30, so we
        # reuse them. Attendance in secondary school counts as full time
        # unless an input says otherwise. DSS Manual 0205.015.00 also accepts
        # some students who attend at least half time.
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("age_in_month", period)
        part_time = person("mo_tanf_attends_secondary_school_part_time", year)
        exception = person("mo_tanf_part_time_student_exception", year)
        student = (
            person("is_in_secondary_school", year)
            & person("mo_tanf_expected_to_complete_secondary_school_before_19", year)
            & (~part_time | exception)
        )
        # An 18-year-old student is someone's child, not a caretaker, when
        # they are claimed as a dependent or live with a parent, or share a
        # tax unit with a marked non-parent caretaker.
        first, second = established_parent_indices(person, period)
        marked = person("mo_tanf_is_non_parent_caretaker", year)
        lives_with_caretaker = (person.tax_unit.sum(marked) - marked) > 0
        in_care = (
            person("is_tax_unit_dependent", year)
            | (first >= 0)
            | (second >= 0)
            | lives_with_caretaker
        )
        # DSS Manual 0210.005.05 requires a child who has never married. The
        # model sees only a current spouse.
        married = person.marital_unit.nb_persons() == 2
        under_18 = age < p.non_student
        return ~married & (under_18 | ((age < p.student) & student & in_care))
