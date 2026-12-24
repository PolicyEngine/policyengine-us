from policyengine_us.model_api import *


class id_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho CHIP annual premium"
    unit = USD
    documentation = (
        "Annual Idaho CHIP premium paid by the tax unit. Per-child monthly "
        "premium with no family cap, tiered by the tax unit's income as a "
        "fraction of the federal poverty line. From 2021, each band starts "
        "strictly above its threshold. No source was found for earlier "
        "years, which keep the bands the model already used: 134% and 151%, "
        "each including its threshold."
    )
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        "https://files.dfm.idaho.gov/dfm-admin-website/rules/2024%20Archive/16/160318.pdf#page=3",
        "https://publicdocuments.dhw.idaho.gov/WebLink/ElectronicFile.aspx?docid=19934&dbid=0&repo=PUBLIC-DOCUMENTS#page=1",
        "https://www.medicaid.gov/CHIP/Downloads/ID/IDCurrentFactsheet.pdf#page=3",
    )

    def formula(tax_unit, period, parameters):
        n_chip_children = add(tax_unit, period, ["is_chip_eligible_child"])
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.id.hhs.chip.premium
        per_child = p.per_child.calc(income_level)
        return n_chip_children * per_child * MONTHS_IN_YEAR

    def formula_2021(tax_unit, period, parameters):
        n_chip_children = add(tax_unit, period, ["is_chip_eligible_child"])
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        scale = parameters(period).gov.states.id.hhs.chip.premium.per_child.copy()
        # Match the stored ratio's precision because 1.33 rounds up in float32.
        scale.thresholds = np.asarray(
            scale.thresholds, dtype=income_level.dtype
        ).tolist()
        per_child = scale.calc(income_level, right=True)
        return n_chip_children * per_child * MONTHS_IN_YEAR
