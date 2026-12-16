from policyengine_us.model_api import *


class va_business_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia business interest deduction"
    documentation = (
        "Schedule ADJ deduction code 116 less the code 117 recovery. The net amount "
        "can be negative, as the instructions enter the recovery as a negative number."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.03/",
        # PDF page 31
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=31",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.va.tax.income.deductions.business_interest
        disallowed = tax_unit("va_disallowed_business_interest", period)
        recovery = tax_unit("va_business_interest_deduction_recovery", period)
        return p.rate * disallowed - recovery
