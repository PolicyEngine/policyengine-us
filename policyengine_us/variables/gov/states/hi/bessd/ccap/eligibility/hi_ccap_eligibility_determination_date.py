from policyengine_us.model_api import *


class hi_ccap_eligibility_determination_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    default_value = date.max
    defined_for = StateCode.HI
    label = "Hawaii CCAP eligibility determination date"
    documentation = (
        "Date of the determination or redetermination governing this benefit "
        "month. Supply the same date throughout a certification. If omitted, "
        "the model assesses assets on the first day of the benefit month."
    )
    # HAR 17-798.3-6(g), -16(e)(1) and -18(a), PDF pages 16, 37 and 40.
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=16",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-20.pdf#page=1",
    )
