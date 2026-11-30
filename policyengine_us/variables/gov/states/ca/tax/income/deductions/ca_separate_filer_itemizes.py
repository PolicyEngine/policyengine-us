from policyengine_us.model_api import *


class ca_separate_filer_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = (
        "Spouse or registered domestic partner itemizes on a separate California return"
    )
    defined_for = StateCode.CA
    definition_period = YEAR
    reference = "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html"
