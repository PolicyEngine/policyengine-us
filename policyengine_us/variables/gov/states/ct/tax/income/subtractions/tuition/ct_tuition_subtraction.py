from policyengine_us.model_api import *


class ct_tuition_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut CHET contribution subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_229.htm#sec_12-701a",
        "https://portal.ct.gov/-/media/drs/forms/2025/income/2025-ct-1040-instructions_1225.pdf#page=9",
    )
    defined_for = StateCode.CT

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ct.tax.income.subtractions.tuition
        filing_status = tax_unit("filing_status", period)
        cap = p.cap[filing_status]
        # Section 12-701a applies one annual cap to contributions and eligible
        # unused contributions from the preceding five taxable years.
        contributions = tax_unit("ct_chet_contributions", period)
        carryforward = tax_unit("ct_chet_eligible_carryforward", period)
        return min_(max_(contributions, 0) + max_(carryforward, 0), cap)
