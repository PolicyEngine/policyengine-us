from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
    possible_parent,
)


def head_start_person_income(person, period, parameters):
    """One person's income under 45 CFR 1305.2, as head_start_gross_income adds it."""
    p = parameters(period).gov.hhs.head_start.income
    income = add(person, period, p.sources)
    for source in p.business_sources:
        income = income + max_(person(source, period), 0)
    return income


class is_outside_head_start_family(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Relative who lives on their own income outside the Head Start family"
    documentation = (
        "A grown child or grandparent and their tax unit are outside the Head "
        "Start family if they appear to support themselves. Separate filing "
        "and income above the guideline are proxies. A grown child receiving "
        "over half their support from a linked resident parent stays in the "
        "family along with their tax unit. Parent IDs must "
        "link the relative to a parent and each minor to a resident parent. "
        "Without parent IDs everyone in the home stays in the family."
    )
    reference = "https://www.ecfr.gov/current/title-45/section-1305.2"

    def formula_2021(person, period, parameters):
        first, second = co_resident_parent_indices(person, period)
        if not np.any((first >= 0) | (second >= 0)):
            return person.filled_array(False)
        minor = person("age", period) < 18
        parent = linked_child_count(person, period, minor) > 0
        units = person.spm_unit.reference_entity.members_entity_id

        def names_parent(index):
            known = np.maximum(index, 0)
            return (index >= 0) & parent[known] & (units[known] == units)

        grown_child = names_parent(first) | names_parent(second)
        # Parents of minors whose ids name somebody in their own SPM unit.
        grandparent = person.filled_array(False)
        for index in (first, second):
            known = np.maximum(index, 0)
            tie = parent & (index >= 0) & (units[known] == units)
            grandparent[index[tie]] = True
        tax_unit = person.tax_unit
        supported = grown_child & person("parent_provides_over_half_of_support", period)
        own_unit = ~tax_unit.any(
            minor | parent | possible_parent(person, period) | supported
        )
        tied = tax_unit.any(grown_child | grandparent)
        income = tax_unit.sum(head_start_person_income(person, period, parameters))
        # Another household may have entered a tax unit size or guideline.
        supports_itself = income > fpg(
            tax_unit.sum(person.filled_array(1)),
            person.household("state_group_str", period),
            period,
            parameters,
        )
        unnamed = person.spm_unit.any(minor & (first < 0) & (second < 0))
        return own_unit & tied & supports_itself & ~unnamed
