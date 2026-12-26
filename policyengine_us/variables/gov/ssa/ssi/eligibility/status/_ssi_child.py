from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)


def _ssi_child(person, period, parameters):
    """Whether each person is a child for SSI (42 USC 1382c(c), 20 CFR 416.1856).

    A child is neither married nor the head of a household, and is under 18,
    or under 22 and a student. SSI's student earned income exclusion has the
    same age limit, so this reads that parameter. An entered household head
    takes precedence. Only when nobody is marked as head do we assume that
    a student aged 18 or over who is the oldest person at home heads it.
    """
    student_age_limit = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student.age_limit
    age = person("age", period)
    head = person("is_household_head", period)
    young_student = (
        (age < student_age_limit)
        & person("is_full_time_student", period)
        & (person.household.any(head) | (age < person.household.max(age)))
    )
    return (
        (person("is_child", period) | young_student)
        & ~_ssi_is_married(person, period)
        & ~head
    )
