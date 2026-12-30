from policyengine_us.model_api import *


class de_claims_refundable_eitc(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Filer claims refundable Delaware EITC"
    unit = USD
    documentation = "Whether the filer claims the refundable over the non-refundable Delaware Earned Income Tax Credit."
    definition_period = YEAR
    defined_for = StateCode.DE

    def formula(tax_unit, period, parameters):
        # Each of the two calculations below runs in a branch of its own. The share of
        # the itemized deductions that is allowed is the same in both, so work it out
        # before they branch, and they inherit it. In them it would open one more
        # branch, which starts without any result and repeats the cash aid and the
        # housing assistance of every state.
        limitation = parameters(period).gov.irs.deductions.itemized.limitation
        if limitation.applies and limitation.obbb.applies:
            tax_unit("de_itemized_deductions_allowed_share", period)
        de_income_tax_if_claiming_refundable_eitc = tax_unit(
            "de_income_tax_if_claiming_refundable_eitc", period
        )
        de_income_tax_if_claiming_non_refundable_eitc = tax_unit(
            "de_income_tax_if_claiming_non_refundable_eitc", period
        )
        return (
            de_income_tax_if_claiming_refundable_eitc
            < de_income_tax_if_claiming_non_refundable_eitc
        )
