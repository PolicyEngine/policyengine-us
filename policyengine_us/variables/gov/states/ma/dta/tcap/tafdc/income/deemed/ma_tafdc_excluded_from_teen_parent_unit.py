from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class ma_tafdc_excluded_from_teen_parent_unit(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from a teen parent's filing unit under the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC)"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-305",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-320",
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        # The teen parent's own unit excludes the deeming parents' tax units.
        # From 2022, it and the parents' unit both exclude separate returns of
        # linked adult siblings and grandparents without a case of their own.
        # The teen parent, their children and the children's other parent stay
        # in the unit regardless of who claims them.
        year = period.this_year
        teen_parent = person("ma_tafdc_teen_parent_living_with_parents", year)
        deeming_parent = person("ma_tafdc_teen_parent_deeming_parent", year)
        first, second = co_resident_parent_indices(person, year)
        child_of_teen_parent = ((first >= 0) & teen_parent[first]) | (
            (second >= 0) & teen_parent[second]
        )
        in_deeming_tax_unit = person.tax_unit.any(deeming_parent)
        own_unit = person.spm_unit("ma_tafdc_teen_parent_own_unit", period)
        teen_or_child = teen_parent | child_of_teen_parent
        outside = own_unit & in_deeming_tax_unit
        # The text of 106 CMR 704.320 and 704.305 read for this rule is in force
        # since January 4, 2022.
        if period.start.year >= 2022:
            child_of_deeming_parent = ((first >= 0) & deeming_parent[first]) | (
                (second >= 0) & deeming_parent[second]
            )
            grown = person("age", year) >= person("ma_tafdc_age_limit", year)
            parent_of_deeming_parent = (
                linked_child_count(person, year, deeming_parent) > 0
            )
            relative = (
                ((child_of_deeming_parent & grown) | parent_of_deeming_parent)
                & ~teen_or_child
                & ~in_deeming_tax_unit
            )
            # A relative with a child or a pregnancy of her own can have a unit of
            # her own, which one amount for the home cannot show. She stays as before.
            own_case = (
                person("ma_tafdc_eligible_dependent", year)
                | person("ma_tafdc_pregnancy_eligible", year)
            ) & ~teen_or_child
            # 106 CMR 704.305(A)(1)(b) requires each parent of the child.
            other_parent = linked_child_count(person, year, child_of_teen_parent) > 0
            outside = outside | (
                person.spm_unit.any(teen_parent)
                & person.tax_unit.any(relative)
                & ~person.tax_unit.any(own_case)
                & ~other_parent
            )
        return outside & ~teen_or_child
