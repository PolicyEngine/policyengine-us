from policyengine_us.model_api import *


class ctc_reserved_for_scholarship_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Child Tax Credit that reserves liability ahead of the scholarship credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/",
        "https://uscode.house.gov/us/usc/t26/s25F/",
    )

    def formula_2027_01_01(tax_unit, period, parameters):
        ctc = tax_unit("ctc", period)
        if parameters(period).gov.irs.credits.ctc.refundable.fully_refundable:
            # In fully refundable years this refund does not use the liability limit.
            ctc = ctc - tax_unit("refundable_ctc", period)

        # Section 24(d)(1)(B) allows a subsequent credit to displace refundable
        # CTC. Use the nonrefundable minimum to avoid a dependency on that refund.
        return where(
            tax_unit("ctc_credit_limit_worksheet_b_applies", period),
            tax_unit("ctc_non_refundable_minimum", period),
            max_(0, ctc),
        )
