from policyengine_us.model_api import *


class ok_other_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma other subtractions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OK
    documentation = (
        "Oklahoma other subtractions from federal adjusted gross income reported on "
        "Form 511, Schedule 511-A, Line 17 (Other subtractions), entered as a positive amount, "
        "excluding subtractions PolicyEngine calculates separately."
    )
    reference = (
        # 2025 Form 511 instructions, Schedule 511-A other subtractions
        # PDF pages 19-20
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=19",
        # 2026 Form 511 instructions, Schedule 511-A other subtractions
        # PDF pages 17-18
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=17",
    )
