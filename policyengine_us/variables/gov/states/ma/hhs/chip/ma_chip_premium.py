from policyengine_us.model_api import *


class ma_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Massachusetts MassHealth annual CHIP premium"
    unit = USD
    documentation = (
        "Annual Massachusetts MassHealth (combination M-CHIP/S-CHIP) "
        "premium paid by the tax unit for CHIP-eligible children. Per-child "
        "monthly premium capped at a three-child family maximum, tiered by "
        "the tax unit's income as a fraction of the federal poverty line."
    )
    definition_period = YEAR
    defined_for = StateCode.MA
    reference = (
        # PDF pages 8-9
        "https://www.mass.gov/doc/130-cmr-506000-masshealth-financial-requirements-4/download#page=8",
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ma-masshealth-wftc-overlay-09252026.pdf#page=49",
    )

    def formula(tax_unit, period, parameters):
        n_chip_children = add(tax_unit, period, ["is_chip_eligible_child"])
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.ma.hhs.chip.premium
        per_child = p.per_child.calc(income_level)
        family_cap = p.family_cap.calc(income_level)
        annual = min_(n_chip_children * per_child, family_cap) * MONTHS_IN_YEAR
        if not n_chip_children.any():
            return annual
        person = tax_unit.members
        common = person("ma_commonhealth_child_eligible", period)
        if not common.any():
            return annual

        # Demonstration Table 3. A CommonHealth child on CHIP pays on
        # that route once, using the same premium formula as on Medicaid.
        chip = person("is_chip_eligible_child", period)
        common_chip = chip & common
        ordinary = min_(tax_unit.sum(chip & ~common) * per_child, family_cap)
        total = 0
        for month in period.get_subperiods(MONTH):
            charges = person("ma_commonhealth_child_premium", month)
            on_chip = tax_unit.sum(where(common_chip, charges, 0))
            on_medicaid = tax_unit.sum(where(~chip, charges, 0))
            # 130 CMR 506.011(A)(6)(a). Collect only the larger bill
            # across Family Assistance and CommonHealth for this unit.
            total = total + max_(ordinary - on_medicaid, on_chip)
        return total
