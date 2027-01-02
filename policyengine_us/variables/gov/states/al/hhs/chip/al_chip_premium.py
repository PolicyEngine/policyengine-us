from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    _entered,
    enrolled_in_chip,
    switched_child,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class al_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Alabama ALL Kids annual enrollment fee"
    unit = USD
    documentation = (
        "Annual Alabama ALL Kids (separate CHIP) enrollment fee paid by "
        "the tax unit for enrolled children. Per-child fee capped at a "
        "family maximum, tiered by the tax unit's income using inclusive "
        "monthly dollar ceilings derived from the year's poverty guidelines. "
        "American Indian and Alaska Native children owe no premium under "
        "42 CFR 457.535. When the return reports enrollment for some "
        "children, a sibling with no enrollment or take-up answer is "
        "treated as unenrolled."
    )
    definition_period = YEAR
    defined_for = StateCode.AL
    reference = (
        "https://www.alabamapublichealth.gov/allkids/premiums-and-copays.html",
        "https://www.alabamapublichealth.gov/allkids/income.html",
        "https://www.alabamapublichealth.gov/allkids/pay-your-premium.html",
        # PDF pages 97, 104
        "https://www.medicaid.gov/CHIP/Downloads/AL-23-0027-CC.pdf#page=97",
        "https://www.ecfr.gov/current/title-42/section-457.535",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # Preserve blank answers only within a partially answered return.
        entered = _entered(person, "chip_enrolled", period)
        child = person("age", period) < parameters(period).gov.hhs.chip.child.max_age
        answered = tax_unit.project(tax_unit.any(child & entered))
        use_enrollment = (
            ~answered | entered | _entered(person, "takes_up_chip_if_eligible", period)
        )
        # 42 CFR 457.535 bars premiums for American Indian and Alaska Native
        # children, whatever the family's income.
        charged = (
            (
                person("is_chip_eligible_child", period)
                | switched_child(person, period, parameters)
            )
            & enrolled_in_chip(person, period)
            & use_enrollment
            & ~person("is_american_indian_or_alaska_native_for_chip", period)
        )
        reported = person("medicaid_current_monthly_household_income", period)
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        family_size = tax_unit("tax_unit_size", period)
        pregnant_count = add(tax_unit, period, ["current_pregnancies"])
        state_group = tax_unit.household("state_group_str", period)
        # Use the same FPG divisor as tax_unit_medicaid_income_level.
        annual_fpg = fpg(family_size + pregnant_count, state_group, period, parameters)
        p = parameters(period).gov.states.al.hhs.chip.enrollment_fee

        def rounded_fee(scale):
            # ADPH's monthly table rounds the 146% and 156% FPL ceilings
            # up to whole dollars. Equality remains in the lower tier.
            # Compare in ratio space at the stored income ratio's precision,
            # following the Medicaid/CHIP eligibility ceiling convention.
            amount = scale.amounts[0]
            for threshold, fee in zip(scale.thresholds[1:], scale.amounts[1:]):
                monthly_limit = np.ceil(
                    np.round(annual_fpg * threshold / MONTHS_IN_YEAR, 2)
                )
                effective_limit = np.asarray(
                    monthly_limit * MONTHS_IN_YEAR / annual_fpg,
                    dtype=income_level.dtype,
                )
                above = where(
                    reported >= 0,
                    reported > tax_unit.project(monthly_limit),
                    tax_unit.project(income_level > effective_limit),
                )
                amount = where(above, fee, amount)
            return amount

        # Price each charged child separately. For mixed tiers apply
        # the charged children's highest family maximum once.
        fees = tax_unit.sum(charged * rounded_fee(p.per_child))
        cap = tax_unit.max(charged * rounded_fee(p.family_cap))
        return min_(fees, cap)
