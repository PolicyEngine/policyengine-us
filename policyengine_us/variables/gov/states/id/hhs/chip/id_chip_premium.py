from policyengine_us.model_api import *


class id_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho CHIP annual premium"
    unit = USD
    documentation = (
        "Annual Idaho CHIP premium paid by the tax unit. Per-child monthly "
        "premium with no family cap, tiered by the tax unit's income as a "
        "fraction of the federal poverty line. From 2026, the first full "
        "calendar year after HB 345 sunset IDAPA 16.03.18, uses the "
        "premium bands in section 8.2.1 of the approved CHIP state plan."
    )
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        "https://www.medicaid.gov/CHIP/Downloads/ID/IDCurrentFactsheet.pdf",
        "https://www.medicaid.gov/CHIP/Downloads/ID/ID-21-0006.pdf#page=114",
        "https://legislature.idaho.gov/wp-content/uploads/sessioninfo/2025/legislation/H0345.pdf#page=10",
    )

    def formula(tax_unit, period, parameters):
        n_chip_children = add(tax_unit, period, ["is_chip_eligible_child"])
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.id.hhs.chip.premium
        per_child = p.per_child.calc(income_level)
        return n_chip_children * per_child * MONTHS_IN_YEAR

    def formula_2026(tax_unit, period, parameters):
        n_chip_children = add(tax_unit, period, ["is_chip_eligible_child"])
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.id.hhs.chip.premium.per_child
        # Section 8.2.1: the medical premium starts strictly above the lower
        # threshold; the combined medical and dental premium starts at the
        # upper threshold. Compare at the stored income ratio's precision.
        lower, upper = np.asarray(p.thresholds[1:], dtype=income_level.dtype)
        per_child = select(
            [income_level >= upper, income_level > lower],
            [p.amounts[2], p.amounts[1]],
            default=p.amounts[0],
        )
        return n_chip_children * per_child * MONTHS_IN_YEAR
