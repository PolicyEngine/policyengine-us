from policyengine_us.model_api import *


class pell_grant_student_is_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Independent student is a parent for Pell Grant income limits"
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1070a/#a-2-D",
        "https://uscode.house.gov/us/usc/t20/s1070a/#b-1-C",
        "https://uscode.house.gov/us/usc/t26/s152/#c-3",
    )

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        # A reported parent can support an adult child outside the age test.
        reported_parent = person("is_parent", period) & person.tax_unit.any(dependent)
        child = person("is_qualifying_child_dependent", period) | person(
            "is_permanently_and_totally_disabled", period
        )
        return ~dependent & (reported_parent | person.tax_unit.any(dependent & child))
