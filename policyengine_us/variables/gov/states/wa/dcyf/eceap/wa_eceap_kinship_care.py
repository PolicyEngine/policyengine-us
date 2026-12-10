from policyengine_us.model_api import *


class wa_eceap_kinship_care(Variable):
    value_type = bool
    entity = Person
    label = "Washington ECEAP applicant is in kinship or relative care"
    definition_period = YEAR
    defined_for = StateCode.WA
    documentation = (
        "Set on the child in kinship or relative care whose application the "
        "SPM unit represents. An SPM unit has one shared ECEAP income result."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/ECEAP-2026-27performancestandards.pdf#page=48",
    )
