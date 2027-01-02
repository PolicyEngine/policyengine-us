from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    eligible_for_chip,
    enrolled_in_chip,
    switched_child,
)


class ks_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas KanCare annual CHIP premium"
    unit = USD
    documentation = (
        "Annual Kansas KanCare separate CHIP premium paid by the tax unit. "
        "One flat monthly premium covers all CHIP-eligible children, tiered "
        "by the tax unit's income as a fraction of the federal poverty line. "
        "American Indian and Alaska Native children owe no premium under 42 CFR 457.535."
    )
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://klrd.gov/2026/03/02/briefing-book-2026-childrens-eligibility-for-chip-mchip-medicaid-and-hcbs-including-information-on-premium-requirements-for-chip/",
        "https://www.ecfr.gov/current/title-42/section-457.535",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # 42 CFR 457.535 bars premiums for American Indian and Alaska Native
        # children. The family still owes its one premium for anyone else covered.
        switched = switched_child(person, period, parameters)
        exempt_child = (person("is_chip_eligible_child", period) | switched) & person(
            "is_american_indian_or_alaska_native_for_chip", period
        )
        has_chip_member = tax_unit.any(
            (eligible_for_chip(person, period) | switched)
            & enrolled_in_chip(person, period)
            & ~exempt_child
        )
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.ks.hhs.chip
        return has_chip_member * p.premium.calc(income_level) * MONTHS_IN_YEAR
