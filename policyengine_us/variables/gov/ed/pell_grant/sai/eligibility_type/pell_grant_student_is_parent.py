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
    )

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        # Leave out dependents recorded as a filer's parent or grandparent, or
        # as unrelated.
        related = dependent & ~fails_child_relationship_test(person, period)
        # The statute says "a parent" without an age limit for the child, so any
        # related dependent younger than the older filer counts as a child. One
        # who is the same age or older doesn't, unless a filer is recorded as a
        # parent below.
        age = person("age", period)
        older_filer_age = person.tax_unit.max(where(dependent, -np.inf, age))
        child = related & (age < older_filer_age)
        # A reported parent needs no age comparison.
        reported_parent = person("is_parent", period) & person.tax_unit.any(related)
        return ~dependent & (person.tax_unit.any(child) | reported_parent)
