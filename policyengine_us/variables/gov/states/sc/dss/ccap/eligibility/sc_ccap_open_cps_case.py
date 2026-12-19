from policyengine_us.model_api import *


class sc_ccap_open_cps_case(Variable):
    value_type = bool
    entity = Person
    label = "Child has an open South Carolina CPS treatment case"
    documentation = (
        "Set for a child in a CPS-In or CPS-Out treatment case managed by a "
        "DSS Human Services case manager."
    )
    definition_period = MONTH
    defined_for = StateCode.SC
    # PDF pages 85–87.
    reference = (
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=85"
    )
