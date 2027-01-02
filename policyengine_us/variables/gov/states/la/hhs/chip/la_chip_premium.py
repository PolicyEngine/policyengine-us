from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    eligible_for_chip,
    enrolled_in_chip,
    switched_child,
)


class la_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Louisiana LaCHIP annual premium"
    unit = USD
    documentation = (
        "Annual Louisiana LaCHIP premium paid by the tax unit. Regular "
        "LaCHIP has no premium; only the LaCHIP Affordable Plan tier "
        "(above 212 percent FPL) charges a flat monthly household premium. "
        "American Indian and Alaska Native children owe no premium under 42 CFR 457.535."
    )
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://ldh.la.gov/faq/category/19",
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
        p = parameters(period).gov.states.la.hhs.chip
        return has_chip_member * p.premium.calc(income_level) * MONTHS_IN_YEAR
