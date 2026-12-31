from policyengine_us.model_api import *


class nd_ccap_kinship_care_covered(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.ND
    label = "Child care covered by North Dakota TANF Kinship Care"
    documentation = (
        "Identifies the child whose care TANF Kinship Care already covers. "
        "The caretaker's waiver status alone does not identify this child."
    )
    reference = "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_90_20.htm"
