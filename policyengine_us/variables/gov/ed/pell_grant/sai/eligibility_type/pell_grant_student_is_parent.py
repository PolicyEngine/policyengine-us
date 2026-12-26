from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    tax_unit_parent_indices,
)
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
        # What the household records comes first. The statute asks whether the
        # student "is a parent", so it doesn't matter who claims the child.
        # is_parent reads parent IDs within the household, so also read those of
        # people on the student's return who live elsewhere.
        named = np.concatenate(tax_unit_parent_indices(person, period))
        named_parent = np.bincount(named[named >= 0], minlength=person.count) > 0
        recorded_parent = person("is_parent", period) | named_parent
        # Ages only fill the gap for dependents without a recorded parent. Leave
        # out those recorded as a filer's parent or grandparent, or as unrelated.
        unresolved = (
            dependent
            & ~fails_child_relationship_test(person, period)
            & ~has_parent_ids(person, period)
        )
        # The statute gives no age limit for the child, so any of them who is
        # younger than the older filer counts as a child.
        age = person("age", period)
        older_filer_age = person.tax_unit.max(where(dependent, -np.inf, age))
        presumed_child = unresolved & (age < older_filer_age)
        return ~dependent & (recorded_parent | person.tax_unit.any(presumed_child))
