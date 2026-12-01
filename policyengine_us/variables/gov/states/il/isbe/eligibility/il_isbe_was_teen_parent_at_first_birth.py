from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class il_isbe_was_teen_parent_at_first_birth(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Parent was a teen at birth of first child"
    definition_period = YEAR
    reference = (
        "https://www.isbe.net/Documents/Prevention-Initiative-Eligibility-Form.pdf#page=3",
        "https://www.isbe.net/Documents/pdg-eg-grant-enrollment-form.pdf#page=2",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        age = person("age", period)

        # A linked firstborn can be an adult, and their parent can be a dependent.
        oldest_linked_child_age = np.full_like(age, -np.inf)
        for parent_indices in co_resident_parent_indices(person, period):
            linked = parent_indices >= 0
            np.maximum.at(oldest_linked_child_age, parent_indices[linked], age[linked])

        # In SPM units without parent IDs, use the oldest minor for tax heads
        # and spouses who have no linked child. Exclude the candidates themselves.
        tax_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        is_proxy_child = person("is_child", period) & ~tax_head_or_spouse
        proxy_child_age = spm_unit.max(where(is_proxy_child, age, -np.inf))
        has_parent_links = spm_unit.any(has_parent_ids(person, period))
        use_proxy = (
            tax_head_or_spouse
            & ~spm_unit.project(has_parent_links)
            & np.isneginf(oldest_linked_child_age)
        )
        oldest_child_age = where(
            use_proxy, spm_unit.project(proxy_child_age), oldest_linked_child_age
        )
        age_at_first_birth = age - oldest_child_age
        p = parameters(period).gov.states.il.isbe.age_threshold
        return spm_unit.any(
            (age_at_first_birth >= 0) & (age_at_first_birth < p.teen_parent)
        )
