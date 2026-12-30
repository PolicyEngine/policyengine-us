from policyengine_us.model_api import *


class tx_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Texas CHIP enrollment fee"
    unit = USD
    documentation = (
        "Annual Texas CHIP enrollment fee. One fee per household, tiered by "
        "modified adjusted gross income as a fraction of the federal poverty "
        "line. Families with at least one CHIP-eligible member pay the fee."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/d-1820-enrollment-fees",
        "https://www.hhs.texas.gov/sites/default/files/documents/chip-state-plan.pdf#page=136",
    )

    def formula(tax_unit, period, parameters):
        has_chip_member = tax_unit.any(tax_unit.members("chip_enrolled", period))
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
