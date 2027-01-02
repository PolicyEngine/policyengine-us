from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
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
        # The relative's return cannot exclude a required parent.
        year = period.this_year
        teen_parent = person("ma_tafdc_teen_parent_living_with_parents", year)
        deeming_parent = person("ma_tafdc_teen_parent_deeming_parent", year)
        first, second = co_resident_parent_indices(person, year)
        child_of_teen_parent = ((first >= 0) & teen_parent[first]) | (
            (second >= 0) & teen_parent[second]
        )
        in_deeming_tax_unit = person.tax_unit.any(deeming_parent)
        own_unit = person.spm_unit("ma_tafdc_teen_parent_effective_own_unit", period)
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
            dependent = person("ma_tafdc_eligible_dependent", year)
            # Under 704.320(B) a dependent sibling belongs with the
            # parents even when a grown sibling claims them for tax.
            sibling = dependent & child_of_deeming_parent & ~teen_or_child
            own_case = (
                (dependent & ~sibling) | person("ma_tafdc_pregnancy_eligible", year)
            ) & ~teen_or_child
            # 106 CMR 704.305(A)(1)(b) requires each parent of a child in
            # the unit, including a dependent sibling in the parents' unit.
            child_in_unit = child_of_teen_parent | (~own_unit & dependent)
            other_parent = linked_child_count(person, year, child_in_unit) > 0
            # Only zero is blank. An absent parent still occupies a slot.
            vacant = (person("parent_1_id", year) == 0) | (
                person("parent_2_id", year) == 0
            )
            remaining = person("own_children_in_household", year) - linked_child_count(
                person, year
            )
            # A count that can be explained by a sibling in the parents'
            # unit does not also establish parenthood of the teen's baby.
            open_sibling = sibling & vacant
            reserved = person.spm_unit.sum(open_sibling) - linked_child_count(
                person, year, open_sibling
            )
            age = person("age_in_month", period)
            row = np.arange(person.count)
            open_other = vacant & ~child_in_unit & ~open_sibling
            others = np.zeros(person.count, dtype=int)
            for member in group_member_indices(person.household):
                others += (
                    (member >= 0)
                    & open_other[member]
                    & (first[member] != row)
                    & (second[member] != row)
                    & (age - age[member] >= PARENT_AGE_GAP)
                )
            # A count that another person at home can explain does not make
            # this person the parent of a child in the unit.
            unlinked = remaining > where(own_unit, reserved, 0) + others
            other_parent |= unlinked & person.spm_unit.any(child_in_unit & vacant)
            outside = outside | (
                person.spm_unit.any(teen_parent)
                & person.tax_unit.any(relative)
                & ~person.tax_unit.any(own_case)
                & ~other_parent
                & ~(sibling & ~own_unit)
            )
            # A grown child on the parents' return can count for deeming
            # without being a dependent child in their assistance unit.
            outside |= (
                person.spm_unit.any(teen_parent)
                & ~own_unit
                & in_deeming_tax_unit
                & child_of_deeming_parent
                & grown
                & ~deeming_parent
                & ~other_parent
                & ~person("is_pregnant", year)
            )
        return outside & ~teen_or_child
