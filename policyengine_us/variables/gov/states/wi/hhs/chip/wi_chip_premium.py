from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    _entered,
    child_premium_income_level,
    enrolled_in_chip,
    modeled_enrollment,
    switched_child,
)
from policyengine_us.variables.gov.hhs.chip.is_chip_eligible_child import (
    eligible_for_child_chip_except_medicaid,
)


class wi_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin BadgerCare Plus annual CHIP premium"
    unit = USD
    documentation = (
        "Annual Wisconsin BadgerCare Plus premium paid by the tax unit for "
        "CHIP-eligible children. Per-child monthly premium with no explicit "
        "family cap, but the state applies the federal 5 percent of income "
        "cost-sharing cap at the assistance-group level. Tiers use each child's "
        "Medicaid household income as a fraction of the federal poverty line. "
        "American Indian and Alaska Native children owe no premium under 42 CFR 457.535."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://www.emhandbooks.wisconsin.gov/bcplus/policyfiles/6/48.1.htm#48.1.1",
        "https://www.ecfr.gov/current/title-42/section-457.535",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        eligible = person("is_chip_eligible_child", period)
        enrolled = enrolled_in_chip(person, period)
        # Core fills missing child eligibility with false when another
        # return supplies it. Restore the calculation on unanswered returns.
        answered = tax_unit.project(
            tax_unit.any(_entered(person, "is_chip_eligible_child", period))
        )
        if answered.any() and not answered.all():
            eligible = where(
                answered,
                eligible,
                eligible_for_child_chip_except_medicaid(person, period, parameters)
                & ~person("is_medicaid_eligible", period),
            )
            explicit = (
                _entered(person, "chip_enrolled", period)
                | _entered(person, "is_chip_eligible", period)
                | _entered(person, "chip_category", period)
            )
            enrolled = where(
                answered | explicit,
                enrolled,
                eligible & modeled_enrollment(person, period),
            )
        # 42 CFR 457.535 bars premiums for American Indian and Alaska Native
        # children, whatever the family's income.
        # 42 CFR 457.10: premiums fall on enrollees, children who have the coverage.
        charged_child = (
            (eligible | switched_child(person, period, parameters))
            & enrolled
            & ~person("is_american_indian_or_alaska_native_for_chip", period)
        )
        income_level = child_premium_income_level(tax_unit, period, parameters)
        scale = parameters(period).gov.states.wi.hhs.chip.premium.per_child
        # Match income precision so exact cutoffs like 231% enter the new tier.
        thresholds = np.asarray(scale.thresholds, dtype=income_level.dtype)
        bracket = np.searchsorted(thresholds, income_level, side="right") - 1
        # Only the first paid tier excludes its lower bound.
        has_premium = np.isfinite(income_level) & (income_level > thresholds[1])
        per_child = where(has_premium, np.asarray(scale.amounts)[bracket], 0)
        return tax_unit.sum(charged_child * per_child) * MONTHS_IN_YEAR
