from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    enrolled_in_chip,
    switched_child,
)


class il_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Illinois All Kids annual premium"
    unit = USD
    documentation = (
        "Annual Illinois All Kids premium paid by the tax unit. Per-child "
        "monthly premium capped at a family maximum, tiered by the tax "
        "unit's income as a fraction of the federal poverty line. Only "
        "applies to families whose children qualify for All Kids Premium "
        "Level 1 or Level 2; lower-income bands (Assist, Share) charge no "
        "premium. "
        "American Indian and Alaska Native children owe no premium under 42 CFR 457.535."
    )
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://hfs.illinois.gov/medicalprograms/allkids/income.html",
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
        n_chip_children = tax_unit.sum(charged_child)
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.il.hhs.chip.premium
        per_child = p.per_child.calc(income_level)
        family_cap = p.family_cap.calc(income_level)
        monthly = min_(n_chip_children * per_child, family_cap)
        return monthly * MONTHS_IN_YEAR
