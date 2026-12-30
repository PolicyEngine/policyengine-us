from policyengine_us.model_api import *


def meets_qualifying_child_age_test(person, period, parameters):
    """IRC 152(c)(3)(A) age test independent of the dependency claim."""
    age = person("age", period)
    p = parameters(period).gov.irs.dependent.ineligible_age
    student = person("is_full_time_student", period)
    age_limit = where(student, p.student, p.non_student)
    return age < age_limit


class is_qualifying_child_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Is a qualifying child dependent based on age test"
    documentation = """
    A qualifying child must meet the age test under IRC 152(c)(3)(A):
    under 19 at end of year, or under 24 if a full-time student.
    is_irs_qualifying_child applies the disability exception and the
    relationship test separately.
    """
    reference = "https://uscode.house.gov/us/usc/t26/s152/#c-3-A"
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"

    def formula(person, period, parameters):
        return meets_qualifying_child_age_test(person, period, parameters)
