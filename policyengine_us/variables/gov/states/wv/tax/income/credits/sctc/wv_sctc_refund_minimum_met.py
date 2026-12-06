from policyengine_us.model_api import *


class wv_sctc_refund_minimum_met(Variable):
    """Test the SCTC remainder after offsetting West Virginia income tax."""

    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "West Virginia SCTC meets the statutory refund minimum"
    reference = "https://code.wvlegislature.gov/11-21-21/"
    defined_for = StateCode.WV

    def formula_2025_01_01(tax_unit, period, parameters):
        available = tax_unit("wv_sctc_amount_available", period)
        amount = tax_unit("wv_sctc", period)
        p = parameters(period).gov.states.wv.tax.income.credits.sctc
        tax = tax_unit("wv_income_tax_before_refundable_credits", period)
        remainder = max_(amount - max_(tax, 0), 0)
        return available & np.isfinite(tax) & (remainder >= p.refund_minimum)
