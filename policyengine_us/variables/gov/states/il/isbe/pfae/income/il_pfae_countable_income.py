from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
)


class il_pfae_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Illinois PFAE countable income"
    unit = USD
    definition_period = YEAR
    reference = "https://www.isbe.net/Documents/Preschool_for_All_Implementation_Manual.pdf#page=73"
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        return person.spm_unit("il_isbe_countable_income", period)

    def formula_2022(person, period, parameters):
        p = parameters(period).gov.states.il.isbe.income
        income = add(person, period, p.countable_sources)
        is_child = person("is_child", period)
        has_links = has_parent_ids(person, period)

        # Only the child's co-resident parents or guardians contribute income.
        first, second = co_resident_parent_indices(person, period)
        linked_income = where(first >= 0, income[first], 0) + where(
            second >= 0, income[second], 0
        )

        # For children without links, use co-resident tax unit filers.
        is_filer = person("is_tax_unit_head", period) | person(
            "is_tax_unit_spouse", period
        )
        household = person.household.reference_entity.members_entity_id
        own_index = np.arange(person.count)
        needs_proxy = is_child & ~has_links
        proxy_income = np.zeros_like(income)
        has_proxy = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(person.tax_unit):
            is_proxy = (
                needs_proxy
                & (member >= 0)
                & (member != own_index)
                & (household[member] == household)
                & is_filer[member]
            )
            proxy_income += where(is_proxy, income[member], 0)
            has_proxy |= is_proxy

        whole_unit_income = person.spm_unit("il_isbe_countable_income", period)
        return where(
            is_child & has_links,
            linked_income,
            where(has_proxy, proxy_income, whole_unit_income),
        )
