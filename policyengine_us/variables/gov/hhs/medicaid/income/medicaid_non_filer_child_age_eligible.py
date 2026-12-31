from policyengine_us.model_api import *


class medicaid_non_filer_child_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Child-age eligible for Medicaid MAGI non-filer household rules"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(3)(iv)"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.household
        age = person("age", period.this_year)
        student = person("is_full_time_student", period.this_year)
        state = person.household("state_code_str", period)
        use_student_age = p.uses_full_time_student_under_21_rule | np.isin(
            state, p.full_time_student_under_21_states
        )
        return (age < p.child_age_limit.non_student) | (
            use_student_age & student & (age < p.child_age_limit.student)
        )
