from policyengine_us.model_api import *


class ct_funeral_honor_guard_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut funeral honor guard compensation subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        # P.A. 26-35, section 18, PDF pages 21 and 34.
        "https://www.cga.ct.gov/2026/act/pa/pdf/2026PA-00035-R00HB-05406-PA.pdf#page=21",
    )

    def formula_2026(tax_unit, period, parameters):
        # P.A. 26-35 applies to taxable years beginning January 1, 2026.
        return max_(tax_unit("ct_funeral_honor_guard_compensation", period), 0)
