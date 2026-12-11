from policyengine_us.model_api import *


class wa_eceap_kinship_care(Variable):
    value_type = bool
    entity = Person
    label = "Washington ECEAP applicant is in kinship or relative care"
    definition_period = YEAR
    defined_for = StateCode.WA
    documentation = (
        "Set on the applicant in kinship or relative care. With no specific "
        "monthly care arrangement, the model derives this child's applicable "
        "income from the reported kinship grant, SSI, and Social Security "
        "components under the standards in effect in the application month. "
        "To report a verified care grant in cents, specify the monthly "
        "care arrangement."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/ECEAP-2026-27performancestandards.pdf#page=48",
    )
