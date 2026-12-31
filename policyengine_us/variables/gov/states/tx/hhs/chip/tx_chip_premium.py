from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import enrolled_in_chip


class tx_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Texas CHIP enrollment fee"
    unit = USD
    documentation = (
        "Annual Texas CHIP enrollment fee. One fee per household, tiered by "
        "modified adjusted gross income as a fraction of the federal poverty "
        "line. Texas Works Handbook D-1810 waives the family fee for a "
        "covered American Indian or Alaska Native child. Perinatal coverage "
        "alone carries no fee (Uniform Managed Care Manual 6.3, item 5)."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/d-1810-general-policy",
        "https://www.ecfr.gov/current/title-42/section-457.535",
        "https://www.hhs.texas.gov/sites/default/files/documents/laws-regulations/handbooks/umcm/6-3.pdf#page=2",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/d-1820-enrollment-fees",
        "https://www.hhs.texas.gov/sites/default/files/documents/chip-state-plan.pdf#page=136",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # 42 CFR 457.10: premiums fall on enrollees, people who have the coverage.
        enrolled = enrolled_in_chip(person, period)
        chargeable = enrolled
        # The cited Texas fee schedule begins in 2021. Preserve earlier
        # results where the model backfills the schedule.
        if period.start.year >= 2021:
            category = person("chip_category", period)
            fee_group = category != category.possible_values.PREGNANT_FCEP
            chargeable = chargeable & fee_group
            # Eligibility can be supplied even when the category is NONE.
            child = (
                person("age", period) < parameters(period).gov.hhs.chip.child.max_age
            )
            exempt_child = (
                (person("is_chip_eligible", period) | enrolled)
                & fee_group
                & child
                & person("is_american_indian_or_alaska_native_for_chip", period)
            )
            chargeable = chargeable & ~person.family.any(exempt_child)
        has_chip_member = tax_unit.any(chargeable)
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.tx.hhs.chip.enrollment_fee
        # D-1820 includes the upper boundary of each fee tier. Compare at
        # the stored income ratio's precision so exact equality stays in
        # the lower tier even when the decimal threshold rounds up.
        fee = 0
        for threshold, amount in zip(p.thresholds, p.amounts):
            cutoff = np.asarray(threshold, dtype=income_level.dtype)
            fee = where(income_level > cutoff, amount, fee)
        return has_chip_member * fee
