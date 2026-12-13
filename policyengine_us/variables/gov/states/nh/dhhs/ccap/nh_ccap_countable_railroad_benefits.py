import numpy as np

from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class nh_ccap_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Railroad benefits counted by the New Hampshire Child Care Scholarship"
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula(person, period, parameters):
        year = period.this_year
        parents = co_resident_parent_indices(person, year)
        grandparent = np.zeros(person.count, dtype=bool)
        for parent in parents:
            for grandparent_slot in parents:
                indices = grandparent_slot[parent[parent >= 0]]
                grandparent[indices[indices >= 0]] = True
        # Tax-unit relationships identify three generations when a minor's
        # parents are not linked.
        unlinked_minor = person("is_child", year) & ~has_parent_ids(person, year)
        unlinked_minor_in_unit = person.tax_unit.any(unlinked_minor)
        filer_parent = person("is_parent_of_filer_or_spouse", year)
        filer_grandparent = person("is_grandparent_of_filer_or_spouse", year)
        filer_parent_present = person.tax_unit.sum(filer_parent) > 0
        inferred = (filer_parent & unlinked_minor_in_unit) | (
            filer_grandparent & filer_parent_present
        )
        railroad = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        return where(grandparent | inferred, 0, railroad)
