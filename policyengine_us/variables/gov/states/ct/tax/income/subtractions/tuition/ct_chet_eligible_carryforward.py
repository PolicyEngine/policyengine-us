from policyengine_us.model_api import *


class ct_chet_eligible_carryforward(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut CHET eligible contribution carryforward"
    documentation = (
        "Unused deductible CHET contributions from the preceding five taxable "
        "years, excluding amounts already deducted or expired. Supply the "
        "available balance before applying this year's deduction cap."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = "https://www.cga.ct.gov/current/pub/chap_229.htm#sec_12-701a"
