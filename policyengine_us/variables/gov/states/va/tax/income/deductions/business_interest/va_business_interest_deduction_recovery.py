from policyengine_us.model_api import *


class va_business_interest_deduction_recovery(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia business interest deduction recovery"
    documentation = (
        "Business interest that Virginia deducted in an earlier year and that the "
        "federal return allows this year as a carryforward, entered as a positive "
        "amount (Schedule ADJ deduction code 117)."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = (
        # PDF page 31
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=31",
    )
