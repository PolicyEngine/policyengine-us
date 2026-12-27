from policyengine_us.model_api import *


class is_medicaid_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid dependent child"
    documentation = (
        "Whether the person is a child in the care of a parent or other "
        "caretaker relative and under the dependent child age limit, before "
        "any test of whether the child is deprived of parental support. The "
        "parent and caretaker relative group (42 CFR 435.110) and the "
        "medically needy parent group (42 CFR 435.310) each apply their own "
        "deprivation rule to this child."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://www.law.cornell.edu/cfr/text/42/435.110",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
        state = person.household("state_code_str", period)
        # A dependent child is under the state's age limit (the 42 CFR
        # 435.4 under-18 floor, or 19 where the state's own rules cover
        # any child under 19; see age_limit.yaml) or, in states electing
        # the 42 CFR 435.4 student option per their state plan S25 page
        # or manual, an 18-year-old "full-time student in a secondary
        # school (or equivalent vocational or technical training)" under
        # the student age limit. The student must be full time
        # (is_full_time_student), and college enrollment alone does not
        # qualify: a full-time student counts when is_in_secondary_school
        # is set or when the student is not a full-time college student,
        # so callers who set only the generic is_full_time_student (or
        # is_in_k12_school) still reach the option. Enrollment under the
        # age limit stands in for the expectation of finishing before 19.
        # NOTE: At 18, is_full_time_student is false unless the caller
        # sets it or is_in_k12_school, so is_in_secondary_school alone
        # does not reach the option. A formula cannot tell an unset
        # is_full_time_student from an explicit false, and an 18-year-old
        # who attends part time must not qualify.
        age = person("age", period)
        dc = p.dependent_child
        in_secondary_school = person("is_in_secondary_school", period)
        is_full_time_student = person("is_full_time_student", period)
        is_college_student = person("is_full_time_college_student", period)
        is_qualifying_student = is_full_time_student & (
            in_secondary_school | ~is_college_student
        )
        elects_student_option = dc.student_option[state].astype(bool)
        age_qualifies = (age < dc.age_limit[state]) | (
            elects_student_option & is_qualifying_student & (age < dc.student_age_limit)
        )
        # The caretaker relationship, including the treatment of foster
        # children, is shared with the adult group's child coverage
        # requirement.
        in_care = person("is_child_of_medicaid_caretaker", period)
        return in_care & age_qualifies
