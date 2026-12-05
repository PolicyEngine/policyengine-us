from policyengine_us.model_api import *


class mt_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    label = "Montana Medicaid LTSS dependent family allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly dependent family member allowance deducted in Montana "
        "institutional Step II patient-liability budgeting (ARM "
        "37.82.1320(4)(d)). Resets to 0 in unspecified months."
    )
    reference = "https://rules.mt.gov/gateway/RuleNo.asp?RN=37%2E82%2E1320"

    def formula(person, period, parameters):
        return 0
