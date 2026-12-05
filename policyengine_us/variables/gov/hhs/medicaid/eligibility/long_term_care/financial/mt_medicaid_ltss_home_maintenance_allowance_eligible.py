from policyengine_us.model_api import *


class mt_medicaid_ltss_home_maintenance_allowance_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Montana Medicaid LTSS single-resident home maintenance allowance eligible"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether a single Montana institutional resident (no community spouse) "
        "qualifies for the $525 monthly home maintenance allowance during a "
        "partial month of institutionalization or a physician-certified "
        "stay of 6 months or less with expected return home (ARM "
        "37.82.1320(2)(c), (7)). Resets to False in unspecified months."
    )
    reference = "https://rules.mt.gov/gateway/RuleNo.asp?RN=37%2E82%2E1320"

    def formula(person, period, parameters):
        return False
