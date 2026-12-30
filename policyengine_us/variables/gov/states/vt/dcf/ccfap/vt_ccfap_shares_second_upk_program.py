from policyengine_us.model_api import *


class vt_ccfap_shares_second_upk_program(Variable):
    value_type = bool
    default_value = False
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.VT
    label = "Shares a second Vermont child care program with a sibling in UPK"
    documentation = (
        "Enter yes for each sibling whose tuition bill and state payment belong "
        "at the second program, including the child in universal prekindergarten "
        "(UPK) and any siblings with free places there. If a child attends both "
        "programs but the bill and payment belong at the first, use only "
        "vt_ccfap_shares_upk_program. Yes here overrides the first entry for "
        "that child. No or a blank leaves the first entry unchanged."
    )
    reference = "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=2"
