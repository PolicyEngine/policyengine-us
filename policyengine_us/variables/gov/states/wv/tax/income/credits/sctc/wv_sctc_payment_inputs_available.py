from policyengine_us.model_api import *


class wv_sctc_payment_inputs_available(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "West Virginia SCTC payment inputs are available and valid"
    reference = "https://code.wvlegislature.gov/11-21-21/"
    defined_for = StateCode.WV

    def formula_2025_01_01(tax_unit, period, parameters):
        confirmed = tax_unit("wv_sctc_payment_facts_available", period)
        covered_tax = tax_unit("wv_sctc_property_tax_paid_on_covered_value", period)
        # Only zero needs confirmation to distinguish it from a blank line.
        return np.isfinite(covered_tax) & (
            (covered_tax > 0) | (confirmed & (covered_tax == 0))
        )
