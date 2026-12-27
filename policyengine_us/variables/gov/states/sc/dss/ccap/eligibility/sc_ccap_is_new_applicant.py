from policyengine_us.model_api import *


class sc_ccap_is_new_applicant(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Family is applying to South Carolina CCAP for the first time or after a break in service"
    documentation = (
        "When omitted, the family is treated as already in the program because "
        "South Carolina has accepted almost no new families since December 2025."
    )
    definition_period = MONTH
    default_value = False
    defined_for = StateCode.SC
    reference = (
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=114"
    )
