from policyengine_us.model_api import *


class vt_ccfap_shares_second_upk_program(Variable):
    value_type = bool
    default_value = False
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.VT
    label = "Shares a second Vermont child care program with a sibling in UPK"
    documentation = (
        "Enter yes for each child attending a second program with a brother "
        "or sister in universal prekindergarten (UPK), including that "
        "preschooler. This entry takes precedence over vt_ccfap_shares_upk_program. "
        "No means the second program was not entered."
    )
    reference = "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=2"
