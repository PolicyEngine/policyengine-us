from policyengine_us.model_api import *


class wa_eceap_kinship_care(Variable):
    value_type = bool
    entity = Person
    label = "Washington ECEAP applicant is in kinship or relative care"
    definition_period = YEAR
    defined_for = StateCode.WA
    documentation = (
        "Set on the applicant in kinship or relative care. With no specific "
        "monthly care arrangement, the model uses the shared SPM family basis "
        "before July 2021. From July 2021, when the family-of-one rule applies, "
        "derive this child's applicable income from the reported kinship grant, "
        "SSI, and Social Security components under the standards in effect "
        "in the application month. July 2024 is the first modeled survivor "
        "listing. Earlier treatment is unknown. From July 2026 no care payments count. "
        "To report a verified total of applicable payments in cents, specify "
        "the monthly care arrangement."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/ECEAP-2026-27performancestandards.pdf#page=48",
    )
