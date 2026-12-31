from policyengine_us.model_api import *


class vt_ccfap_shares_upk_program(Variable):
    value_type = bool
    default_value = False
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.VT
    label = "Shares a Vermont child care program with a family member in UPK"
    documentation = (
        "Enter yes for each child enrolled at the same program as a child of "
        "the family in universal prekindergarten (UPK), including that "
        "preschooler. From 2026 enter each child's charge after UPK or one "
        "unit bill if the program includes a child in reported free care and "
        "a preschooler and covers everyone sharing the bill. Mark children "
        "at a second program with vt_ccfap_shares_second_upk_program instead. "
        "No means not entered. Mark siblings together or each payment offsets "
        "only that child's own reported bill, including for poverty expenses."
    )
    reference = "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=2"
