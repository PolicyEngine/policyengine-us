from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    enrolled_in_chip,
    switched_child,
)


class in_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana Hoosier Healthwise Package C monthly premium"
    unit = USD
    documentation = (
        "Monthly Indiana Hoosier Healthwise Package C (separate CHIP) "
        "premium paid by the tax unit. The state charges one rate for "
        "families with one CHIP-eligible child and a second, fixed rate "
        "for families with two or more, tiered by the tax unit's income "
        "as a fraction of the federal poverty line. Defined monthly because "
        "the state paused premiums from March 2020 through July 2024. "
        "American Indian and Alaska Native children owe no premium under 42 CFR 457.535."
    )
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.medicaid.gov/CHIP/Downloads/IN-23-0016.pdf#page=121",
        "https://www.in.gov/medicaid/members/member-programs/hhw-package-c-medworks-premium/",
        # The pause ends July 1, 2024, "with invoices sent in July for August
        # benefits".
        "https://www.in.gov/medicaid/providers/files/bulletins/BT202461.pdf#page=1",
        "https://www.ecfr.gov/current/title-42/section-457.535",
    )

    def formula(tax_unit, period, parameters):
        # The child count is a count and the income level a ratio, so both are
        # read at the enclosing year rather than divided into monthly values.
        year = period.this_year
        person = tax_unit.members
        # 42 CFR 457.535 bars premiums for American Indian and Alaska Native
        # children, whatever the family's income.
        # 42 CFR 457.10: premiums fall on enrollees, children who have the coverage.
        charged_child = (
            (
                person("is_chip_eligible_child", year)
                | switched_child(person, year, parameters)
            )
            & enrolled_in_chip(person, year)
            & ~person("is_american_indian_or_alaska_native_for_chip", year)
        )
        n_chip_children = tax_unit.sum(charged_child)
        income_level = tax_unit("tax_unit_medicaid_income_level", year)
        p = parameters(period).gov.states["in"].hhs.chip.premium
        # CHIP state plan section 8.2.1 specifies exclusive lower bounds
        # (e.g. over 175% through 200% FPL), not whole-percent increments.
        rate_one = p.rate_one_child.calc(income_level, right=True)
        rate_two_plus = p.rate_two_or_more_children.calc(income_level, right=True)
        monthly = where(n_chip_children >= 2, rate_two_plus, rate_one)
        return (n_chip_children > 0) * monthly
