from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    child_premium_income_level,
    enrolled_in_chip,
    switched_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class ma_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Massachusetts MassHealth annual CHIP premium"
    unit = USD
    documentation = (
        "Annual Massachusetts MassHealth (combination M-CHIP/S-CHIP) "
        "premium paid by the tax unit for CHIP-eligible children. Per-child "
        "monthly premium capped at a three-child family maximum, tiered by "
        "the income of the child in the family with the lowest percentage "
        "of the poverty line for children at or below 300% of poverty. "
        "American Indian and Alaska Native children owe no premium under "
        "42 CFR 457.535."
    )
    definition_period = YEAR
    defined_for = StateCode.MA
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/130-CMR-506-011",
        "https://www.ecfr.gov/current/title-42/section-457.535",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # 42 CFR 457.535 bars premiums for American Indian and Alaska Native
        # children, whatever the family's income.
        # 42 CFR 457.10: premiums fall on enrollees, children who have the coverage.
        charged_child = (
            (
                person("is_chip_eligible_child", period)
                | switched_child(person, period, parameters)
            )
            & enrolled_in_chip(person, period)
            & ~person("is_american_indian_or_alaska_native_for_chip", period)
        )
        income_level = child_premium_income_level(tax_unit, period, parameters)
        p = parameters(period).gov.states.ma.hhs.chip.premium
        # 130 CMR 506.011(A)(4) includes children who owe no premium if they
        # belong to the same premium billing family group.
        child = person("age", period) < parameters(period).gov.hhs.chip.child.max_age
        first, second = co_resident_parent_indices(person, period)
        core = person("is_tax_unit_head_or_spouse", period) | child

        def linked(members):
            return ((first >= 0) & members[first]) | ((second >= 0) & members[second])

        own = child & linked(core)
        partners = np.zeros(person.count, dtype=bool)
        partners[first[own & (first >= 0)]] = True
        partners[second[own & (second >= 0)]] = True
        family = ~has_parent_ids(person, period) | linked(core | partners)
        group = (child | charged_child) & family
        lowest = -tax_unit.max(where(group, -income_level, -np.inf))
        income_level = where(
            group & (income_level <= p.lowest_child_income_limit),
            tax_unit.project(lowest),
            income_level,
        )
        # 130 CMR 506.011(B)(3) sets exclusive lower bounds.
        per_child = p.per_child.calc(income_level, right=True)
        caps = p.family_cap.calc(income_level, right=True)
        family_cap = tax_unit.max(where(charged_child, caps, 0))
        # Retain the existing family limit when children span different tiers.
        mixed = tax_unit.any(charged_child & (caps != tax_unit.project(family_cap)))
        if mixed.any():
            unit_level = tax_unit("tax_unit_medicaid_income_level", period)
            family_cap = where(
                mixed, p.family_cap.calc(unit_level, right=True), family_cap
            )
        monthly = min_(tax_unit.sum(charged_child * per_child), family_cap)
        return monthly * MONTHS_IN_YEAR
