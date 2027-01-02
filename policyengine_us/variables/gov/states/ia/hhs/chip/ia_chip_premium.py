from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    enrolled_in_chip,
    switched_child,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ia_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa Hawki annual premium"
    unit = USD
    documentation = (
        "Annual Iowa Hawki (separate CHIP) premium paid by the tax unit. "
        "Per-child monthly premium capped at a family maximum, tiered by "
        "the tax unit's income as a fraction of the federal poverty line. "
        "American Indian and Alaska Native children are exempt from premiums "
        "under 42 CFR 457.535."
    )
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/rule/441.86.8.pdf",
        "https://hhs.iowa.gov/media/10189/download?inline=",
        "https://www.ecfr.gov/current/title-42/section-457.535",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # 42 CFR 457.10: premiums fall on enrollees, children who have the coverage.
        eligible = (
            person("is_chip_eligible_child", period)
            | switched_child(person, period, parameters)
        ) & enrolled_in_chip(person, period)
        exempt = person("is_american_indian_or_alaska_native_for_chip", period)
        # 441 IAC 86.8(2)"a"(1) exempts each child before the family cap.
        charged_children = tax_unit.sum(eligible & ~exempt)
        p = parameters(period).gov.states.ia.hhs.chip.premium

        # Use the same household size as tax_unit_medicaid_income_level.
        # A stored 32-bit ratio can lose the last cent of the original MAGI.
        size = tax_unit("tax_unit_size", period) + add(
            tax_unit, period, ["current_pregnancies"]
        )
        state_group = tax_unit.household("state_group_str", period)
        guideline = np.asarray(
            fpg(size, state_group, period, parameters), dtype=np.float64
        )
        income = tax_unit("medicaid_magi", period).astype(np.float64)
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        computed_level = (income / guideline).astype(income_level.dtype)
        # An override in another tax unit can leave this unit a zero.
        use_magi = (income_level == 0) | (income_level == computed_level)
        income_cents = np.rint(income * 100)
        guideline_cents = np.rint(guideline * 100)
        level_from_cents = income_cents / guideline_cents

        # Both paid tiers include the lower bound. For a supplied ratio,
        # match its precision on a copy without changing shared thresholds.
        def premium_at_income(scale):
            ratio_scale = scale.copy()
            ratio_scale.thresholds = np.asarray(
                scale.thresholds, dtype=income_level.dtype
            ).tolist()
            return where(
                use_magi, scale.calc(level_from_cents), ratio_scale.calc(income_level)
            )

        per_child = premium_at_income(p.per_child)
        family_cap = premium_at_income(p.family_cap)
        monthly = min_(charged_children * per_child, family_cap)
        return monthly * MONTHS_IN_YEAR
