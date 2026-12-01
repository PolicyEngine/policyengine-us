from policyengine_us.model_api import where


def meets_dependent_child_age_test(person, period, age_limit):
    year = period.this_year
    age = person("age", year)
    # Secondary or K-12 enrollment represents qualifying full-time study.
    secondary_student = person("is_in_secondary_school", year) | person(
        "is_in_k12_school", year
    )
    return age < where(secondary_student, age_limit.student, age_limit.non_student)
