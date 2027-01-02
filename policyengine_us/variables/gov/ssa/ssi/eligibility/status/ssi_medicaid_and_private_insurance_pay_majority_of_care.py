from policyengine_us.model_api import *


class ssi_medicaid_and_private_insurance_pay_majority_of_care(Variable):
    value_type = bool
    default_value = False
    entity = Person
    label = "Medicaid and private health insurance together pay more than half the cost of care for SSI purposes"
    documentation = (
        "Both Medicaid and private health insurance contribute, and their combined "
        "payments cover or are expected to cover more than half the cost of care "
        "for the month. If private insurance pays that much alone, enter "
        "ssi_private_insurance_helps_pay_majority_of_care."
    )
    definition_period = MONTH
    reference = (
        "https://www.ssa.gov/OP_Home/ssact/title16b/1611.htm#act-b1611-e-1-b",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500520011",
    )
