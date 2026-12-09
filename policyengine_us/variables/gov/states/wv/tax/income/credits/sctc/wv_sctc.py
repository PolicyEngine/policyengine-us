from policyengine_us.model_api import *


class wv_sctc(Variable):
    value_type = float
    entity = TaxUnit
    label = "West Virginia senior citizens tax credit"
    defined_for = "wv_sctc_eligible"
    unit = USD
    definition_period = YEAR
    reference = "https://code.wvlegislature.gov/11-21-21/"

    def formula(tax_unit, period):
        # W. Va. Code §11-21-21(a)(2) and (b)(2)(B) award the taxes paid
        # on the covered homestead assessment, as reported on SCTC-A.
        taxes_paid = tax_unit("wv_sctc_property_tax_paid_on_covered_value", period)
        return max_(taxes_paid, 0)
