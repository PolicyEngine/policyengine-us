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
        # or manual, an 18-year-old full-time student under the student
        # age limit. The is_full_time_student proxy is
        # broader than the regulation's "full-time student in a secondary
        # school (or ... vocational or technical training)" - it also
        # captures full-time college students. It is not gated on
        # is_in_secondary_school because nothing populates that input (no
        # formula, no dataset mapping), so the gate would deny the option
        # in any household that does not set an input most users never
        # see; at age 18 only college enrollment carries microdata
        # signal, so even this proxy fires on the wrong group there -
        # both resolve once the dataset maps CPS secondary enrollment.
        age = person("age", period)
        dc = p.dependent_child
        is_student = person("is_full_time_student", period)
        elects_student_option = dc.student_option[state].astype(bool)
        age_qualifies = (age < dc.age_limit[state]) | (
            elects_student_option & is_student & (age < dc.student_age_limit)
        )
        # The caretaker relationship, including the treatment of foster
        # children, is shared with the adult group's child coverage
        # requirement.
        in_care = person("is_child_of_medicaid_caretaker", period)
        return in_care & age_qualifies
