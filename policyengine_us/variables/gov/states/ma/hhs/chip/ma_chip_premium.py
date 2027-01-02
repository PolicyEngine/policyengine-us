from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    child_premium_income_level,
    enrolled_in_chip,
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
        "each child's Medicaid household income as a fraction of the poverty line. "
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
            person("is_chip_eligible_child", period)
            & enrolled_in_chip(person, period)
            & ~person("is_american_indian_or_alaska_native_for_chip", period)
        )
        income_level = child_premium_income_level(tax_unit, period, parameters)
        p = parameters(period).gov.states.ma.hhs.chip.premium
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
