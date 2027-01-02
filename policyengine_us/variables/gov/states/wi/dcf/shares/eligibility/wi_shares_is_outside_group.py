from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
    possible_parent,
)


class wi_shares_is_outside_group(Variable):
    value_type = bool
    entity = Person
    label = "Adult outside the Wisconsin Shares assistance group"
    documentation = (
        "Under section 4.1 from October 2023, each minor must identify a "
        "resident parent aged 19 or older who files a return before the "
        "model excludes a grandparent or grown sibling. Excluding another "
        "adult requires two distinct parent IDs for every minor."
    )
    definition_period = MONTH
    defined_for = StateCode.WI
    reference = "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=18"

    def formula_2023_10_01(person, period, parameters):
        year = period.this_year
        unit = person.spm_unit
        unit_id = unit.reference_entity.members_entity_id
        age = person("age", year)
        child = age < 18
        filer = person("is_tax_unit_head_or_spouse", year)
        rows = co_resident_parent_indices(person, year)

        # Identify every minor's parents, including those who do not file.
        parent = np.zeros(person.count, dtype=bool)
        has_filing_parent = np.zeros(person.count, dtype=bool)
        for index in rows:
            local = child & (index >= 0) & (unit_id[index] == unit_id)
            parent[index[local]] = True
            has_filing_parent |= local & (age[index] >= 19) & filer[index]

        # Follow the links in both directions from each adult parent.
        relative = np.zeros(person.count, dtype=bool)
        for index in rows:
            local = ~child & (index >= 0) & (unit_id[index] == unit_id)
            relative[index[local & parent]] = True
            relative |= local & parent[index]

        spouse = person.marital_unit.any(parent) | (
            filer & person.tax_unit.any(filer & parent)
        )
        # Separate returns can identify a couple without a joint marital
        # unit. With more than two adults the reports may not identify a pair.
        reports_spouse = (
            ~child
            & filer
            & (person.marital_unit.nb_persons() == 1)
            & person.tax_unit("cohabitating_spouses", year)
        )
        spouse = spouse | (
            reports_spouse
            & (unit.sum(~child) == 2)
            & (unit.sum(reports_spouse) == 2)
            & unit.any(parent & reports_spouse)
            & ~person.tax_unit.any(parent)
        )
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        both = (first != 0) & (second != 0) & (first != second)
        both_named = ~unit.any(child & ~both)

        # A direct generational link takes precedence over an inferred couple.
        other = ~child & ~parent & ~(spouse & ~relative)
        own_child = possible_parent(person, year) | (
            linked_child_count(person, year, child) > 0
        )
        outside = other & (age >= 19) & ~own_child & (relative | both_named)
        # Keep the whole unit if any child's or adult's status is unresolved.
        settled = (
            unit.any(child)
            & ~unit.any(child & ~has_filing_parent)
            & ~unit.any(other & ~outside)
        )
        return outside & settled
