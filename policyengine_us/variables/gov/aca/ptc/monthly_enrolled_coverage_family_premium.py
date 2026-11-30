from policyengine_us.model_api import *


class monthly_enrolled_coverage_family_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Supplied monthly enrolled premium for the coverage family"
    unit = USD
    definition_period = MONTH
    default_value = -1.0
    documentation = (
        "Use when the policy premiums for the coverage family are known. "
        "Supply zero for a month with no premium. The default of -1 indicates "
        "that the model should estimate the family's premium."
    )
