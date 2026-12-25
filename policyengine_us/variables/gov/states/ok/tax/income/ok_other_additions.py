from policyengine_us.model_api import *


class ok_other_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma other additions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OK
    documentation = (
        "Oklahoma other additions to federal adjusted gross income reported on "
        "Form 511, Schedule 511-B, Line 9 (Other additions), entered as a positive amount."
    )
    reference = (
        # 2025 Form 511 instructions, Schedule 511-B other additions
        # PDF pages 21-22
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=21",
        # 2026 Form 511 instructions, Schedule 511-B other additions
        # PDF pages 19-20
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=19",
    )
