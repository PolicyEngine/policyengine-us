from policyengine_us.model_api import *


class ia_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa Hawki annual premium"
    unit = USD
    documentation = (
        "Annual Iowa Hawki (separate CHIP) premium paid by the tax unit. "
        "Per-child monthly premium capped at a family maximum, tiered by "
        "the tax unit's income as a fraction of the federal poverty line. "
        "The exemption for American Indian and Alaska Native children "
        "(42 CFR 457.535) is not modeled."
    )
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/rule/02-05-2025.441.86.8.pdf",
        "https://hhs.iowa.gov/media/10189/download?inline=",
    )

    def formula(tax_unit, period, parameters):
        n_chip_children = add(tax_unit, period, ["is_chip_eligible_child"])
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.ia.hhs.chip.premium

        # 441 IAC 86.8(2) includes the lower bound of each paid tier.
        # Match threshold precision to the income ratio so an exact boundary
        # is not assigned to the preceding tier by floating-point conversion.
        def premium_at_income(scale):
            scale = scale.copy()
            scale.thresholds = np.asarray(
                scale.thresholds, dtype=income_level.dtype
            ).tolist()
            return scale.calc(income_level)

        per_child = premium_at_income(p.per_child)
        family_cap = premium_at_income(p.family_cap)
        monthly = min_(n_chip_children * per_child, family_cap)
        return monthly * MONTHS_IN_YEAR
