from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    tax_unit_parent_indices,
)


def parent_of_filer_or_spouse(person, period):
    """Identify parents by flag or by either filer's parent IDs in this tax unit."""
    parent = person("is_parent_of_filer_or_spouse", period).copy()
    filer = person("is_tax_unit_head_or_spouse", period)
    for slot in tax_unit_parent_indices(person, period):
        parent[slot[filer & (slot >= 0)]] = True
    return parent


class is_parent_or_grandparent_of_filer_or_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Is a parent or grandparent of the filer or spouse"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/152#d_2_C"

    def formula(person, period, parameters):
        return parent_of_filer_or_spouse(person, period) | person(
            "is_grandparent_of_filer_or_spouse", period
        )
