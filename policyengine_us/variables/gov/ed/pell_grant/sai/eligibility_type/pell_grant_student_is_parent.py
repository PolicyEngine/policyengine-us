from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)


class pell_grant_student_is_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Independent student is a parent for Pell Grant income limits"
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1070a/#a-2-D",
        "https://uscode.house.gov/us/usc/t20/s1070a/#b-1-C",
        "https://uscode.house.gov/us/usc/t26/s152/#c",
    )

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        # A related dependent who meets the age test or is permanently and
        # totally disabled is a child.
        child = dependent & person("is_irs_qualifying_child", period)
        # A reported parent can support a related adult child of any age.
        related = dependent & ~fails_child_relationship_test(person, period)
        reported_parent = person("is_parent", period) & person.tax_unit.any(related)
        return ~dependent & (person.tax_unit.any(child) | reported_parent)
