from policyengine_us.model_api import *


class co_sales_tax_refund(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado sales tax refund"
    documentation = (
        "Colorado TABOR state sales tax refund for the modeled eligibility tax year. "
        "PolicyEngine includes this refund in co_refundable_credits for that tax "
        "year, even when the return is filed and the refund is paid later. This is "
        "the residual sales tax refund mechanism and is separate from the one-time "
        "Colorado Cash Back payment. The in_effect parameter controls years with a "
        "refund."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        # C.R.S. 39-22-2003(1)(a) defines a "qualified individual"; (2) allows
        # the refund only for a tax year whose fiscal year had excess state
        # revenues; (3) sets the per-person refund amount and its doubling for
        # a joint return.
        "https://leg.colorado.gov/sites/default/files/images/olls/crs2023-title-39.pdf",
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2022.pdf#page=23",
    )
    defined_for = "co_sales_tax_refund_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.tax.income.credits.sales_tax_refund
        eligible_count = add(tax_unit, period, ["co_sales_tax_refund_person_eligible"])
        if p.amount.flat_amount_enabled:
            amount = p.amount.amount
        else:
            # C.R.S. 39-22-2003(3)(c)-(d) uses the sole qualified person's
            # income on a mixed joint return and aggregate income for two.
            mixed_joint = tax_unit("tax_unit_is_joint", period) & (eligible_count == 1)
            agi = where(
                mixed_joint,
                tax_unit("co_sales_tax_refund_qualifying_agi", period),
                tax_unit("co_modified_agi", period),
            )
            amount = p.amount.scale.calc(agi)
        return eligible_count * amount * p.in_effect
