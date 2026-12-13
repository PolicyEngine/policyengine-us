from policyengine_us.model_api import *


class sc_ssi_state_supplement_spousal_deeming_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Exempt from South Carolina OSS spousal resource deeming"
    documentation = (
        "Supply whether the institutional spousal deeming exception applies."
    )
    reference = "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_402.docx"
