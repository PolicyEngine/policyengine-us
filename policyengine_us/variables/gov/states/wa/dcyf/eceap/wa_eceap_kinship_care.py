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
        "until July 2021 for preschool and July 2024 for Birth to Three. Then "
        "derive this child's applicable income from the reported kinship grant, "
        "SSI, and Social Security components under the standards in effect "
        "in the application month. The 2021-22 standards count the grant, SSI "
        "and disability insurance. Survivor benefits join them in July 2024. "
        "From July 2026 no care payments count. "
        "To report a verified total of applicable payments in cents, specify "
        "the monthly care arrangement."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/ECEAP-2026-27performancestandards.pdf#page=48",
    )
