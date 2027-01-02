from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    enrolled_in_chip,
    switched_child,
)


class id_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho CHIP annual premium"
    unit = USD
    documentation = (
        "Annual Idaho CHIP premium paid by the tax unit. Per-child monthly "
        "premium with no family cap, tiered by the tax unit's income as a "
        "fraction of the federal poverty line. Each band starts strictly "
        "above its threshold. "
        "American Indian and Alaska Native children owe no premium under 42 CFR 457.535."
    )
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        "https://adminrules.idaho.gov/rules/2015%20Archive/16/0318.pdf#page=4",
        "https://files.dfm.idaho.gov/dfm-admin-website/rules/2024%20Archive/16/160318.pdf#page=3",
        "https://publicdocuments.dhw.idaho.gov/WebLink/ElectronicFile.aspx?docid=19934&dbid=0&repo=PUBLIC-DOCUMENTS#page=1",
        "https://www.medicaid.gov/CHIP/Downloads/ID/IDCurrentFactsheet.pdf#page=3",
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
        scale = parameters(period).gov.states.id.hhs.chip.premium.per_child.copy()
        # Match the stored ratio's precision because 1.33 rounds up in float32.
        scale.thresholds = np.asarray(
            scale.thresholds, dtype=income_level.dtype
        ).tolist()
        per_child = scale.calc(income_level, right=True)
        return n_chip_children * per_child * MONTHS_IN_YEAR
