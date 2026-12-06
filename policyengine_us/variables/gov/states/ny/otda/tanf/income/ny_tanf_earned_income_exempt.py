from policyengine_us.model_api import *


class ny_tanf_earned_income_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Person whose earned income is exempt for New York TANF"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://dos.ny.gov/system/files/documents/2023/02/020123.pdf#page=22"
    documentation = (
        "New York exempts all earned income of a dependent child who is a "
        "full-time or part-time student. The model has no part-time student "
        "input outside secondary school."
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        in_secondary_school = person("is_in_secondary_school", year)
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        under_age_limit = age < where(in_secondary_school, p.student, p.non_student)
        # A minor counts without the tax-dependent flag, except a minor who
        # heads a tax unit with their own dependents.
        is_dependent = person("is_tax_unit_dependent", year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        caretaker = head_or_spouse & (person.tax_unit("tax_unit_dependents", year) > 0)
        dependent_child = (
            under_age_limit & ~caretaker & (is_dependent | (age < p.non_student))
        )
        student = person("is_full_time_student", year) | in_secondary_school
        return dependent_child & student
